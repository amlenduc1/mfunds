"""
Database initialization script
Creates database schema
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.database import init_database, reset_database
import config

def main():
    print("🚀 MFunds AI - Database Initialization")
    print("=" * 50)
    
    # Check if database exists
    db_exists = config.DB_PATH.exists()
    
    if db_exists:
        print(f"⚠️  Database already exists at: {config.DB_PATH}")
        response = input("Do you want to reset it? (yes/no): ").strip().lower()
        
        if response == 'yes':
            print("\n🔄 Resetting database...")
            reset_database()
            print("✅ Database reset complete!")
        else:
            print("\n✅ Using existing database")
    else:
        print(f"📁 Creating new database at: {config.DB_PATH}")
        init_database()
        print("✅ Database created successfully!")
    
    print("\n" + "=" * 50)
    print("Next steps:")
    print("1. Run: python scripts\\fetch_mf_data.py")
    print("2. Then start the app: streamlit run app.py")
    print("=" * 50)

if __name__ == "__main__":
    main()
