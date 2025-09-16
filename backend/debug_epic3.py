#!/usr/bin/env python3
"""
Debug script - Check Epic 3 database connection and data
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# Load environment variables
load_dotenv(dotenv_path=Path(__file__).with_name(".env"), override=True)

def build_db_url_from_env():
    full = os.getenv("DATABASE_URL")
    if full:
        return full

    return URL.create(
        "postgresql+psycopg2",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME"),
        query={"sslmode": os.getenv("DB_SSLMODE", "require")},
    )

def debug_database():
    """Debug database connection and data"""
    print("🔍 Epic 3 Database Debug")
    print("=" * 50)
    
    try:
        # Create database connection
        engine = create_engine(
            build_db_url_from_env(),
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            future=True,
        )
        
        print("✅ Database connection successful")
        
        # Check if table exists
        table_name = os.getenv("STREET_FURNITURE_TABLE", "street_furniture")
        print(f"📋 Checking table: {table_name}")
        
        with engine.begin() as conn:
            # Check if table exists
            result = conn.execute(text(f"""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = '{table_name}'
                );
            """)).scalar()
            
            if not result:
                print(f"❌ Table {table_name} does not exist!")
                return
            else:
                print(f"✅ Table {table_name} exists")
            
            # Check table structure
            print("\n📊 Table structure:")
            columns = conn.execute(text(f"""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_name = '{table_name}'
                ORDER BY ordinal_position;
            """)).fetchall()
            
            for col in columns:
                print(f"  - {col[0]}: {col[1]} ({'NULL' if col[2] == 'YES' else 'NOT NULL'})")
            
            # Check total data count
            total_count = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
            print(f"\n📈 Total records: {total_count}")
            
            if total_count == 0:
                print("❌ No data in table!")
                return
            
            # Check records with coordinates
            coord_count = conn.execute(text(f"""
                SELECT COUNT(*) FROM {table_name} 
                WHERE latitude IS NOT NULL AND longitude IS NOT NULL
            """)).scalar()
            print(f"📍 Records with coordinates: {coord_count}")
            
            # Check asset_type_clean distribution
            print("\n🏷️ asset_type_clean distribution:")
            type_dist = conn.execute(text(f"""
                SELECT asset_type_clean, COUNT(*) as count
                FROM {table_name}
                WHERE asset_type_clean IS NOT NULL
                GROUP BY asset_type_clean
                ORDER BY count DESC
                LIMIT 10;
            """)).fetchall()
            
            for row in type_dist:
                print(f"  - {row[0]}: {row[1]} records")
            
            # Check sample data
            print("\n🔍 Sample data (first 5 records):")
            samples = conn.execute(text(f"""
                SELECT id, description, asset_type_clean, latitude, longitude
                FROM {table_name}
                WHERE latitude IS NOT NULL AND longitude IS NOT NULL
                LIMIT 5;
            """)).fetchall()
            
            for i, sample in enumerate(samples, 1):
                print(f"  {i}. ID: {sample[0]}")
                print(f"    Description: {sample[1] or 'N/A'}")
                print(f"    Type: {sample[2] or 'N/A'}")
                print(f"    Coordinates: ({sample[3]}, {sample[4]})")
                print()
            
            # Test search queries
            print("🔍 Testing search queries:")
            test_queries = [
                ("bicycle", "Search 'bicycle'"),
                ("bollard", "Search 'bollard'"),
                ("", "No search term, show only records with coordinates")
            ]
            
            for query, desc in test_queries:
                if query:
                    search_sql = text(f"""
                        SELECT COUNT(*) FROM {table_name}
                        WHERE latitude IS NOT NULL AND longitude IS NOT NULL
                        AND (LOWER(description) LIKE :query 
                             OR LOWER(asset_type) LIKE :query
                             OR LOWER(asset_type_clean) LIKE :query
                             OR LOWER(location_desc) LIKE :query)
                    """)
                    count = conn.execute(search_sql, {"query": f"%{query.lower()}%"}).scalar()
                else:
                    count = coord_count
                
                print(f"  {desc}: {count} records")
            
        print("\n✅ Database debug completed")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_database()