from sqlalchemy import create_engine, Boolean, Column, Integer, String, Float, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime, timezone
import os

from dotenv import load_dotenv

load_dotenv()
# implicit SQLite, ca programul sa mearga fara configurare; in Docker folosim PostgreSQL
DATABASE_URL = os.getenv("DATABASE_URL") or "sqlite:///prices.db"

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Product(Base):
    __tablename__ = "products"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    target_price = Column(Float)
    
    listings = relationship("ProductListing", back_populates="product", cascade="all, delete-orphan")
    alert = relationship("SentAlert", uselist=False, cascade="all, delete-orphan")

class ProductListing(Base):
    __tablename__ = "product_listings"
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"))
    store_name = Column(String)
    url = Column(String)
    
    product = relationship("Product", back_populates="listings")
    history = relationship("PriceHistory", back_populates="listing", cascade="all, delete-orphan", order_by="PriceHistory.id")
    failure = relationship("ListingFailure", uselist=False, cascade="all, delete-orphan")

class PriceHistory(Base):
    __tablename__ = "price_history"
    
    id = Column(Integer, primary_key=True, index=True)
    listing_id = Column(Integer, ForeignKey("product_listings.id"))
    price = Column(Float)
    timestamp = Column(DateTime, default=utc_now)
    
    listing = relationship("ProductListing", back_populates="history")

class SentAlert(Base):
    """Exista cat timp pretul este sub tinta si alerta a fost deja trimisa."""
    __tablename__ = "sent_alerts"

    product_id = Column(Integer, ForeignKey("products.id"), primary_key=True)
    sent_at = Column(DateTime, default=utc_now)

class ListingFailure(Base):
    """Esecurile consecutive ale unui link; se sterge la prima citire reusita."""
    __tablename__ = "listing_failures"

    listing_id = Column(Integer, ForeignKey("product_listings.id"), primary_key=True)
    count = Column(Integer, nullable=False)
    notified = Column(Boolean, nullable=False)

def init_db():
    Base.metadata.create_all(bind=engine)
