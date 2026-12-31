import os, hmac, hashlib, secrets, base64, json, time
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base, sessionmaker, Session, relationship

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_URL = os.getenv('DATABASE_URL', f"sqlite:///{os.path.join(ROOT, 'safestep.db')}")
engine = create_engine(DB_URL, connect_args={'check_same_thread': False} if DB_URL.startswith('sqlite') else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()
SECRET = os.getenv('SAFE_STEP_SECRET', 'CHANGE_THIS_DEVELOPMENT_SECRET_BEFORE_DEPLOYMENT')

class User(Base):
    __tablename__='users'
    id=Column(Integer, primary_key=True); name=Column(String(100), nullable=False); email=Column(String(255), unique=True, index=True, nullable=False)
    phone=Column(String(30), default=''); password_hash=Column(String(300), nullable=False); created_at=Column(DateTime, default=datetime.utcnow)
    contacts=relationship('Contact', back_populates='owner', cascade='all, delete-orphan')
class Contact(Base):
    __tablename__='contacts'
    id=Column(Integer, primary_key=True); user_id=Column(Integer, ForeignKey('users.id'), index=True); name=Column(String(100)); phone=Column(String(30)); category=Column(String(30), default='family')
    owner=relationship('User', back_populates='contacts')
class Report(Base):
    __tablename__='reports'
    id=Column(Integer, primary_key=True); user_id=Column(Integer, ForeignKey('users.id')); category=Column(String(60)); description=Column(Text); sentiment=Column(String(20)); severity=Column(Integer); latitude=Column(Float); longitude=Column(Float); place=Column(String(200), default=''); status=Column(String(30), default='unverified'); created_at=Column(DateTime, default=datetime.utcnow)
class SOS(Base):
    __tablename__='sos_alerts'
    id=Column(Integer, primary_key=True); user_id=Column(Integer, ForeignKey('users.id')); latitude=Column(Float); longitude=Column(Float); message=Column(Text); status=Column(String(30), default='created'); created_at=Column(DateTime, default=datetime.utcnow)
Base.metadata.create_all(engine)

app=FastAPI(title='SAFE STEP API', version='1.0.0', description='Safety navigation and emergency assistance MVP')
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()
def hash_password(p):
    salt=secrets.token_bytes(16); dk=hashlib.pbkdf2_hmac('sha256',p.encode(),salt,260000)
    return base64.b64encode(salt+dk).decode()
def verify_password(p, stored):
    raw=base64.b64decode(stored.encode()); return hmac.compare_digest(raw[16:],hashlib.pbkdf2_hmac('sha256',p.encode(),raw[:16],260000))
def token_for(user_id):
    payload=base64.urlsafe_b64encode(json.dumps({'sub':user_id,'exp':int(time.time())+60*60*24*7}).encode()).decode().rstrip('=')
    sig=base64.urlsafe_b64encode(hmac.new(SECRET.encode(),payload.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    return payload+'.'+sig
def current_user(authorization: Optional[str]=Header(None), s:Session=Depends(db)):
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Please log in')
    try:
        payload,sig=authorization[7:].split('.'); expected=base64.urlsafe_b64encode(hmac.new(SECRET.encode(),payload.encode(),hashlib.sha256).digest()).decode().rstrip('=')
        if not hmac.compare_digest(sig,expected): raise ValueError()
        data=json.loads(base64.urlsafe_b64decode(payload+'='*(-len(payload)%4)))
        if data['exp']<time.time(): raise ValueError()
        user=s.get(User,int(data['sub']))
        if not user: raise ValueError()
        return user
    except Exception: raise HTTPException(401,'Session expired. Please log in again.')

class Register(BaseModel): name:str=Field(min_length=2,max_length=100); email:str; phone:str=''; password:str=Field(min_length=8,max_length=128)
class Login(BaseModel): email:str; password:str
class ContactIn(BaseModel): name:str=Field(min_length=1,max_length=100); phone:str=Field(min_length=5,max_length=30); category:str='family'
class ReportIn(BaseModel): category:str; description:str=Field(min_length=5,max_length=2000); latitude:float; longitude:float; place:str=''
class SOSIn(BaseModel): latitude:float; longitude:float; message:str='I need help. Please contact me.'

@app.get('/api/health')
def health(): return {'status':'ok','app':'SAFE STEP','version':'1.0.0'}
@app.post('/api/register')
def register(x:Register,s:Session=Depends(db)):
    email=x.email.strip().lower()
    if '@' not in email: raise HTTPException(400,'Enter a valid email address')
    if s.query(User).filter_by(email=email).first(): raise HTTPException(409,'Email already registered')
    u=User(name=x.name.strip(),email=email,phone=x.phone,password_hash=hash_password(x.password)); s.add(u); s.commit(); s.refresh(u)
    return {'token':token_for(u.id),'user':{'id':u.id,'name':u.name,'email':u.email,'phone':u.phone}}
@app.post('/api/login')
def login(x:Login,s:Session=Depends(db)):
    u=s.query(User).filter_by(email=x.email.strip().lower()).first()
    if not u or not verify_password(x.password,u.password_hash): raise HTTPException(401,'Incorrect email or password')
    return {'token':token_for(u.id),'user':{'id':u.id,'name':u.name,'email':u.email,'phone':u.phone}}
@app.get('/api/me')
def me(u:User=Depends(current_user)): return {'id':u.id,'name':u.name,'email':u.email,'phone':u.phone}
@app.get('/api/contacts')
def contacts(u:User=Depends(current_user),s:Session=Depends(db)):
    return [{'id':c.id,'name':c.name,'phone':c.phone,'category':c.category} for c in s.query(Contact).filter_by(user_id=u.id).all()]
@app.post('/api/contacts')
def add_contact(x:ContactIn,u:User=Depends(current_user),s:Session=Depends(db)):
    if x.category not in ['family','security','friend']: raise HTTPException(400,'Category must be family, security or friend')
    c=Contact(user_id=u.id,name=x.name,phone=x.phone,category=x.category); s.add(c); s.commit(); s.refresh(c)
    return {'id':c.id,'name':c.name,'phone':c.phone,'category':c.category}
@app.delete('/api/contacts/{cid}')
def delete_contact(cid:int,u:User=Depends(current_user),s:Session=Depends(db)):
    c=s.query(Contact).filter_by(id=cid,user_id=u.id).first()
    if not c: raise HTTPException(404,'Contact not found')
    s.delete(c); s.commit(); return {'deleted':True}

NEGATIVE={'dark':('poor_lighting',2),'lighting':('poor_lighting',2),'harass':('harassment',5),'follow':('suspicious_activity',4),'unsafe':('unsafe_area',4),'isolated':('isolated_road',3),'deserted':('isolated_road',3),'stalk':('harassment',5),'threat':('threat',5),'broken':('road_condition',1),'positive':('positive_experience',-2),'safe':('positive_experience',-2),'crowded':('public_activity',-1),'well lit':('positive_experience',-1)}
def analyse(text,category):
    t=text.lower(); score=0; matched=[]
    for word,(label,weight) in NEGATIVE.items():
        if word in t: score+=weight; matched.append(word)
    if category in ['harassment','suspicious activity','threat']: score=max(score,4)
    if category in ['poor lighting','isolated road']: score=max(score,2)
    if category in ['positive experience','well-lit/public area']: score=min(score,-1)
    sentiment='negative' if score>=2 else ('positive' if score<=-1 else 'neutral')
    severity=max(1,min(5,score if score>0 else 1))
    return sentiment,severity,matched
@app.post('/api/reports')
def add_report(x:ReportIn,u:User=Depends(current_user),s:Session=Depends(db)):
    if not (-90<=x.latitude<=90 and -180<=x.longitude<=180): raise HTTPException(400,'Invalid coordinates')
    sent,severity,matched=analyse(x.description,x.category.lower())
    r=Report(user_id=u.id,category=x.category,description=x.description,latitude=x.latitude,longitude=x.longitude,place=x.place,sentiment=sent,severity=severity)
    s.add(r); s.commit(); s.refresh(r)
    return {'id':r.id,'sentiment':sent,'severity':severity,'matched_signals':matched,'status':'unverified','note':'AI-assisted text analysis only; this is not verification of an incident.'}
@app.get('/api/reports')
def list_reports(lat:Optional[float]=None,lon:Optional[float]=None,s:Session=Depends(db),u:User=Depends(current_user)):
    q=s.query(Report).order_by(Report.created_at.desc()).limit(300).all(); out=[]
    for r in q:
        if lat is not None and lon is not None and abs(r.latitude-lat)>0.15 or lat is not None and lon is not None and abs(r.longitude-lon)>0.15: continue
        out.append({'id':r.id,'category':r.category,'description':r.description,'sentiment':r.sentiment,'severity':r.severity,'latitude':r.latitude,'longitude':r.longitude,'place':r.place,'status':r.status,'created_at':r.created_at.isoformat()+'Z'})
    return out
@app.get('/api/score')
def safety_score(lat:float,lon:float,s:Session=Depends(db),u:User=Depends(current_user)):
    reports=s.query(Report).all(); relevant=[r for r in reports if abs(r.latitude-lat)<0.01 and abs(r.longitude-lon)<0.01]
    # Conservative MVP estimate; reports are unverified and capped so a single report cannot dominate.
    penalty=min(55,sum(max(0,r.severity)*2 for r in relevant if r.sentiment=='negative')*0.35)
    bonus=min(10,len([r for r in relevant if r.sentiment=='positive'])*1.0)
    score=max(10,min(95,75-penalty+bonus))
    return {'score':round(score),'confidence':'low' if len(relevant)<5 else 'moderate','reports_considered':len(relevant),'message':'Indicative estimate from limited community reports, not a guarantee of safety.'}
@app.post('/api/sos')
def create_sos(x:SOSIn,u:User=Depends(current_user),s:Session=Depends(db)):
    a=SOS(user_id=u.id,latitude=x.latitude,longitude=x.longitude,message=x.message); s.add(a); s.commit(); s.refresh(a)
    contacts=s.query(Contact).filter_by(user_id=u.id).all()
    return {'id':a.id,'status':'created','message':'SOS saved in SAFE STEP. No SMS has been sent unless an SMS provider is configured.','location_url':f'https://maps.google.com/?q={x.latitude},{x.longitude}','contacts':[{'name':c.name,'phone':c.phone,'category':c.category} for c in contacts],'police_call':'112','sms_delivery':'not_configured','created_at':a.created_at.isoformat()+'Z'}
@app.get('/api/sos')
def sos_history(u:User=Depends(current_user),s:Session=Depends(db)):
    return [{'id':a.id,'status':a.status,'latitude':a.latitude,'longitude':a.longitude,'message':a.message,'created_at':a.created_at.isoformat()+'Z'} for a in s.query(SOS).filter_by(user_id=u.id).order_by(SOS.created_at.desc()).limit(50).all()]

app.mount('/',StaticFiles(directory=os.path.join(ROOT,'frontend'),html=True),name='frontend')
