from app import app, db
from models import Student
from sqlalchemy import text

with app.app_context():

    with db.engine.connect() as connection:
        
        # 1️⃣ Add marks_obtained column
        try:
            connection.execute(
                text("ALTER TABLE assignment_submissions ADD COLUMN marks_obtained FLOAT DEFAULT NULL")
            )
            connection.commit()
            print("✅ marks_obtained column added")
        except Exception as e:
            if "duplicate column" in str(e).lower():
                print("⚠️  marks_obtained already exists, skipping...")
            else:
                print(f"❌ Error: {e}")
        
        # 2️⃣ Add feedback column
        try:
            connection.execute(
                text("ALTER TABLE assignment_submissions ADD COLUMN feedback TEXT DEFAULT NULL")
            )
            connection.commit()
            print("✅ feedback column added")
        except Exception as e:
            if "duplicate column" in str(e).lower():
                print("⚠️  feedback already exists, skipping...")
            else:
                print(f"❌ Error: {e}")
        
        # 3️⃣ Add graded_at column
        try:
            connection.execute(
                text("ALTER TABLE assignment_submissions ADD COLUMN graded_at DATETIME DEFAULT NULL")
            )
            connection.commit()
            print("✅ graded_at column added")
        except Exception as e:
            if "duplicate column" in str(e).lower():
                print("⚠️  graded_at already exists, skipping...")
            else:
                print(f"❌ Error: {e}")

    print("🎉 Migration completed!")