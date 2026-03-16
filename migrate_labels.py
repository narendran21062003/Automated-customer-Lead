import sqlite3
from config import DB_NAME

def migrate():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    mapping = {
        'HOT': 'High Priority',
        'WARM': 'Medium Priority',
        'COOL': 'Low Priority',
        'COLD': 'Unqualified'
    }
    
    for old, new in mapping.items():
        c.execute("UPDATE leads SET lead_heat = ? WHERE lead_heat = ?", (new, old))
        print(f"Updated {c.rowcount} leads from {old} to {new}")
        
    conn.commit()
    conn.close()
    print("Migration successful.")

if __name__ == "__main__":
    migrate()
