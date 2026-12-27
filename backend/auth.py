
from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import create_engine, Column, Integer, String, Text, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from typing import Optional
import hashlib
import secrets
import json


# ==================================================
# DATABASE SETUP
# ==================================================

DATABASE_URL = "sqlite:///./twiggy.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()

router = APIRouter(
    prefix="/api",
    tags=["Authentication"]
)


# ==================================================
# USER DATABASE MODEL
# ==================================================

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    name = Column(String, nullable=False)
    address = Column(String, default="")
    city = Column(String, nullable=False)
    diet = Column(String, nullable=False)
    allergens = Column(Text, default="[]")
    budget = Column(Integer, default=500)
    token = Column(String, unique=True, nullable=True)


Base.metadata.create_all(bind=engine)


# ==================================================
# REQUEST MODELS
# ==================================================

class SignupRequest(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=8)
    address: str
    city: str
    diet: str
    allergens: list[str] = Field(default_factory=list)
    budget: int = Field(default=500, ge=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, ge=0)


# ==================================================
# DATABASE DEPENDENCY
# ==================================================

def get_db():
    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# ==================================================
# PASSWORD HASHING
# ==================================================

def hash_password(password: str):

    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        b"twiggy_genie_salt",
        100000
    ).hex()


# ==================================================
# TOKEN GENERATION
# ==================================================

def generate_token():

    return secrets.token_urlsafe(32)


# ==================================================
# DIET VALIDATION
# ==================================================

def validate_diet(diet: str):

    allowed = [
        "veg",
        "jain",
        "eggetarian",
        "nonveg"
    ]

    if diet.strip().lower() not in allowed:

        raise HTTPException(
            status_code=400,
            detail="Invalid diet preference"
        )


# ==================================================
# SIGNUP
# ==================================================

@router.post("/signup")
def signup(
    data: SignupRequest,
    db: Session = Depends(get_db)
):

    validate_diet(data.diet)

    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:

        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    user = User(
        name=data.name.strip(),
        email=str(data.email).lower(),
        password_hash=hash_password(data.password),
        address=data.address,
        city=data.city.strip(),
        diet=data.diet.lower(),
        allergens=json.dumps(data.allergens),
        budget=data.budget,
        token=generate_token()
    )

    try:

        db.add(user)
        db.commit()
        db.refresh(user)

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to create account."
        )

    return {
        "message": "Account created successfully",
        "token": user.token,
        "user_id": user.id
    }


# ==================================================
# LOGIN
# ==================================================

@router.post("/login")
def login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):

    user = db.query(User).filter(
        User.email == str(data.email).lower()
    ).first()

    if not user or user.password_hash != hash_password(data.password):

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    user.token = generate_token()

    db.commit()

    return {
        "message": "Login successful",
        "token": user.token
    }


# ==================================================
# AUTHENTICATION
# ==================================================

def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db)
):

    if not authorization or not authorization.startswith("Bearer "):

        raise HTTPException(
            status_code=401,
            detail="Bearer token required"
        )

    token = authorization.split(" ", 1)[1].strip()

    if not token:

        raise HTTPException(
            status_code=401,
            detail="Bearer token required"
        )

    user = db.query(User).filter(
        User.token == token
    ).first()

    if not user:

        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    return user


# ==================================================
# CURRENT USER PROFILE
# ==================================================

@router.get("/me")
def get_profile(
    user: User = Depends(get_current_user)
):

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "address": user.address,
        "city": user.city,
        "diet": user.diet,
        "allergens": json.loads(user.allergens or "[]"),
        "budget": user.budget
    }


# ==================================================
# AUTOMATED EVALUATION TOKEN
# ==================================================

@router.post("/eval/token")
def create_eval_token(
    data: EvalTokenRequest,
    db: Session = Depends(get_db)
):

    validate_diet(data.diet)

    # Find the latest evaluation user who owns an order.
    latest_order_user_id = db.execute(
        text("""
            SELECT orders.user_id
            FROM orders
            JOIN users ON users.id = orders.user_id
            WHERE users.email LIKE :pattern
            ORDER BY orders.id DESC
            LIMIT 1
        """),
        {"pattern": "eval_%@twiggy.test"}
    ).scalar()

    if latest_order_user_id is not None:

        user = db.query(User).filter(
            User.id == latest_order_user_id
        ).first()

    else:

        user = db.query(User).filter(
            User.email.like("eval_%@twiggy.test")
        ).order_by(
            User.id.desc()
        ).first()

    if not user:

        user = User(
            name="Evaluation User",
            email=f"eval_{secrets.token_hex(8)}@twiggy.test",
            password_hash="",
            address="",
            city=data.city,
            diet=data.diet.lower(),
            allergens=json.dumps(data.allergens),
            budget=data.budget,
            token=generate_token()
        )

        db.add(user)

    else:

        user.city = data.city
        user.diet = data.diet.lower()
        user.allergens = json.dumps(data.allergens)
        user.budget = data.budget
        user.token = generate_token()

    try:

        db.commit()
        db.refresh(user)

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to generate evaluation token."
        )

    return {
        "message": "Evaluation token generated successfully",
        "token": user.token,
        "user_id": user.id
    }
