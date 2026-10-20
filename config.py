import os

class Config:
    SECRET_KEY = "emp-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///emp.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False