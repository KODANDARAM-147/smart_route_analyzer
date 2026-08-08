import sqlite3
import random
import math
import werkzeug.security

DB_PATH = 'smart_bus_network.db'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT DEFAULT 'User Profile',
            role TEXT NOT NULL DEFAULT 'user',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute("PRAGMA table_info(users)")
    cols = [row[1] for row in cursor.fetchall()]
    if 'full_name' not in cols:
        cursor.execute("ALTER TABLE users ADD COLUMN full_name TEXT DEFAULT 'User Profile'")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS stops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stop_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            zone TEXT,
            active INTEGER DEFAULT 1
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS routes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_stop_id TEXT NOT NULL,
            target_stop_id TEXT NOT NULL,
            distance_km REAL NOT NULL,
            travel_time_min REAL NOT NULL,
            peak_travel_time_min REAL NOT NULL,
            active INTEGER DEFAULT 1,
            FOREIGN KEY(source_stop_id) REFERENCES stops(stop_id) ON DELETE CASCADE,
            FOREIGN KEY(target_stop_id) REFERENCES stops(stop_id) ON DELETE CASCADE,
            UNIQUE(source_stop_id, target_stop_id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS query_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_stop_id TEXT,
            target_stop_id TEXT,
            distance_km REAL,
            path_json TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    admin_pass = werkzeug.security.generate_password_hash('kodanda')
    user_pass = werkzeug.security.generate_password_hash('user123')

    cursor.execute('SELECT COUNT(*) FROM users')
    if cursor.fetchone()[0] == 0:
        cursor.execute('INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)', ('admin', admin_pass, 'Administrator', 'admin'))
        cursor.execute('INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)', ('user', user_pass, 'Public User', 'user'))
    else:
        cursor.execute('UPDATE users SET password_hash = ? WHERE username = ?', (admin_pass, 'admin'))
        
    conn.commit()
    conn.close()

def seed_database():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('DELETE FROM routes')
    cursor.execute('DELETE FROM stops')
    cursor.execute('DELETE FROM query_history')
    
    real_ap_stops = [
        # --- MADANAPALLE & PILERU REGION ---
        ("BS001", "Madanapalle Central RTC Bus Station", 13.5504, 78.5027, "Madanapalle & Chittoor"),
        ("BS002", "Madanapalle Angallu Circle Stop", 13.5901, 78.4720, "Madanapalle & Chittoor"),
        ("BS003", "Madanapalle BT College Stop", 13.5562, 78.5085, "Madanapalle & Chittoor"),
        ("BS004", "Horsley Hills Entry Gate Stop", 13.6521, 78.3970, "Madanapalle & Chittoor"),
        ("BS005", "Punganur RTC Bus Stand", 13.3645, 78.5812, "Madanapalle & Chittoor"),
        ("BS006", "Palamaner Bus Depot", 13.2001, 78.7502, "Madanapalle & Chittoor"),
        ("BS101", "Pileru RTC Bus Stand (NH140 Highway)", 13.7314, 78.9482, "Madanapalle & Chittoor"),

        # --- TIRUPATI REGION ---
        ("BS007", "Tirupati Central RTC Bus Station", 13.6288, 79.4192, "Tirupati Region"),
        ("BS008", "Tirupati Alipiri Bus Stand", 13.6492, 79.4012, "Tirupati Region"),
        ("BS009", "Tirumala Hill Top Bus Depot", 13.6833, 79.3496, "Tirupati Region"),
        ("BS010", "Renigunta Junction Bus Station", 13.6510, 79.5100, "Tirupati Region"),
        ("BS011", "SV University Main Gate Stop", 13.6335, 79.4005, "Tirupati Region"),
        ("BS012", "Tirupati Ramanuja Circle Stop", 13.6250, 79.4280, "Tirupati Region"),
        ("BS013", "Srikalahasti RTC Bus Stand", 13.7498, 79.6984, "Tirupati Region"),
        ("BS014", "Puttur Bus Stand", 13.4411, 79.5521, "Tirupati Region"),
        ("BS015", "Nagari RTC Bus Stand", 13.3241, 79.5842, "Tirupati Region"),

        # --- CHENNAI INTERSTATE METRO ---
        ("BS016", "Chennai CMBT Koyambedu Bus Terminus", 13.0694, 80.1948, "Chennai Interstate"),
        ("BS017", "Chennai Kilambakkam KCBT Terminal", 12.8335, 80.0825, "Chennai Interstate"),
        ("BS018", "Chennai Madhavaram Bus Terminus", 13.1500, 80.2280, "Chennai Interstate"),
        ("BS019", "Chennai Central Railway Station Stop", 13.0827, 80.2757, "Chennai Interstate"),
        ("BS020", "Chennai Guindy Bus Depot", 13.0067, 80.2020, "Chennai Interstate"),
        ("BS021", "Chennai Red Hills Bus Stand", 13.1872, 80.1983, "Chennai Interstate"),
        ("BS022", "Tiruvallur Bus Depot", 13.1432, 79.9083, "Chennai Interstate"),

        # --- CHITTOOR & SOUTHERN AP ---
        ("BS023", "Chittoor RTC Bus Station", 13.2172, 79.1003, "Madanapalle & Chittoor"),
        ("BS024", "Chittoor Collectorate Circle", 13.2250, 79.1080, "Madanapalle & Chittoor"),
        ("BS025", "Kanipakam Temple Bus Stop", 13.2842, 79.0289, "Madanapalle & Chittoor"),

        # --- KADAPA & RAYALASEEMA ---
        ("BS026", "Kadapa Central RTC Bus Station", 14.4673, 78.8242, "Kadapa & Rayalaseema"),
        ("BS027", "Kadapa Seven Roads Circle", 14.4715, 78.8210, "Kadapa & Rayalaseema"),
        ("BS028", "RIMS Kadapa Bus Stop", 14.4510, 78.8450, "Kadapa & Rayalaseema"),
        ("BS029", "Rajampet RTC Bus Stand", 14.1834, 79.1554, "Kadapa & Rayalaseema"),
        ("BS030", "Proddatur RTC Bus Station", 14.7501, 78.5521, "Kadapa & Rayalaseema"),
        ("BS031", "Jammalamadugu Bus Stand", 14.8341, 78.3842, "Kadapa & Rayalaseema"),
        ("BS032", "Pulivendula Bus Station", 14.4172, 78.2312, "Kadapa & Rayalaseema"),
        ("BS033", "Rayachoty RTC Bus Depot", 14.0562, 78.7521, "Kadapa & Rayalaseema"),

        # --- ANANTAPUR & KURNOOL ---
        ("BS034", "Anantapur Central RTC Bus Stand", 14.6819, 77.6006, "Anantapur & Kurnool"),
        ("BS035", "Anantapur Clock Tower Circle", 14.6850, 77.6035, "Anantapur & Kurnool"),
        ("BS036", "Hindupur RTC Bus Station", 13.8291, 77.4921, "Anantapur & Kurnool"),
        ("BS037", "Dharmavaram Bus Stand", 14.4123, 77.7210, "Anantapur & Kurnool"),
        ("BS038", "Guntakal Bus Terminal", 15.1680, 77.3640, "Anantapur & Kurnool"),
        ("BS039", "Kurnool Central RTC Bus Station", 15.8281, 78.0373, "Anantapur & Kurnool"),
        ("BS040", "Kurnool Kondareddy Buroju Stop", 15.8320, 78.0410, "Anantapur & Kurnool"),
        ("BS041", "Nandyal Central RTC Bus Station", 15.4782, 78.4831, "Anantapur & Kurnool"),
        ("BS042", "Adoni RTC Bus Stand", 15.6321, 77.2751, "Anantapur & Kurnool"),
        ("BS043", "Dhone RTC Bus Stand", 15.3980, 77.8720, "Anantapur & Kurnool"),

        # --- NELLORE & SOUTH COASTAL AP ---
        ("BS044", "Nellore Central RTC Bus Station", 14.4426, 79.9865, "Nellore & Coastal AP"),
        ("BS045", "Nellore Atmakur Bus Stand", 14.4501, 79.9780, "Nellore & Coastal AP"),
        ("BS046", "Gudur RTC Bus Depot", 14.1481, 79.8512, "Nellore & Coastal AP"),
        ("BS047", "Kavali Bus Depot", 14.9123, 79.9921, "Nellore & Coastal AP"),
        ("BS048", "Sullurpeta RTC Bus Stand", 13.7021, 79.9950, "Nellore & Coastal AP"),
        ("BS049", "Sriharikota SHAR Road Gate", 13.7250, 80.2010, "Nellore & Coastal AP"),

        # --- ONGOLE & CENTRAL COASTAL AP ---
        ("BS050", "Ongole Central RTC Bus Stand", 15.5057, 80.0499, "Guntur & Ongole"),
        ("BS051", "Ongole Trunk Road Circle Stop", 15.5090, 80.0450, "Guntur & Ongole"),
        ("BS052", "Chirala RTC Bus Station", 15.8241, 80.3521, "Guntur & Ongole"),
        ("BS053", "Bapatla Bus Stand", 15.9042, 80.4681, "Guntur & Ongole"),
        ("BS054", "Markapur RTC Bus Stand", 15.7381, 79.2710, "Guntur & Ongole"),

        # --- GUNTUR & AMARAVATI ---
        ("BS055", "NTR Bus Station Guntur", 16.3067, 80.4365, "Guntur & Ongole"),
        ("BS056", "Guntur Collectorate Circle", 16.3021, 80.4410, "Guntur & Ongole"),
        ("BS057", "Amaravati AP Secretariat Stop", 16.5132, 80.5180, "Guntur & Ongole"),
        ("BS058", "Narasaraopet RTC Bus Depot", 16.2361, 80.0481, "Guntur & Ongole"),
        ("BS059", "Tenali Bus Terminal", 16.2432, 80.6410, "Guntur & Ongole"),
        ("BS060", "Mangalagiri Bus Stand", 16.4380, 80.5510, "Guntur & Ongole"),

        # --- VIJAYAWADA CAPITAL METRO ---
        ("BS061", "Pandit Nehru Bus Station Vijayawada (PNBS)", 16.5062, 80.6480, "Vijayawada Region"),
        ("BS062", "Vijayawada Benz Circle Stop", 16.5015, 80.6552, "Vijayawada Region"),
        ("BS063", "Ramavarappadu Ring Vijayawada", 16.5281, 80.6750, "Vijayawada Region"),
        ("BS064", "Vijayawada Railway Station East Gate", 16.5180, 80.6210, "Vijayawada Region"),
        ("BS065", "Vijayawada Old Bus Stand", 16.5120, 80.6280, "Vijayawada Region"),
        ("BS066", "Gannavaram International Airport Gate", 16.5304, 80.7968, "Vijayawada Region"),
        ("BS067", "Nuzvid Bus Stand", 16.7881, 80.8451, "Vijayawada Region"),
        ("BS068", "Gudivada RTC Bus Station", 16.4321, 80.9950, "Vijayawada Region"),
        ("BS069", "Machilipatnam RTC Bus Stand", 16.1821, 81.1340, "Vijayawada Region"),

        # --- ELURU & GODAVARI REGION ---
        ("BS070", "Eluru Central RTC Bus Station", 16.7107, 81.0952, "Godavari Region"),
        ("BS071", "Tadepalligudem Bus Depot", 16.8123, 81.5280, "Godavari Region"),
        ("BS072", "Tanuku Bus Depot", 16.7580, 81.6810, "Godavari Region"),
        ("BS073", "Rajahmundry Central RTC Complex", 16.9891, 81.7835, "Godavari Region"),
        ("BS074", "Rajahmundry Kotipalli Bus Stand", 16.9950, 81.7750, "Godavari Region"),
        ("BS075", "Ravulapalem Bus Stand", 16.7521, 81.8410, "Godavari Region"),
        ("BS076", "Amalapuram RTC Bus Complex", 16.5781, 82.0051, "Godavari Region"),
        ("BS077", "Kakinada Central RTC Bus Complex", 16.9891, 82.2475, "Godavari Region"),
        ("BS078", "Kakinada Bhanugudi Junction Stop", 16.9780, 82.2350, "Godavari Region"),
        ("BS079", "Peddapuram Bus Depot", 17.0781, 82.1380, "Godavari Region"),
        ("BS080", "Tuni RTC Bus Station", 17.3550, 82.5481, "Godavari Region"),
        ("BS081", "Anakapalle RTC Bus Stand", 17.6881, 83.0080, "Godavari Region"),

        # --- VISAKHAPATNAM METRO REGION ---
        ("BS082", "Dwaraka Bus Station Visakhapatnam (RTC Complex)", 17.7281, 83.3085, "Visakhapatnam Region"),
        ("BS083", "Vizag Maddilapalem Bus Station", 17.7340, 83.3210, "Visakhapatnam Region"),
        ("BS084", "Vizag Gajuwaka RTC Bus Stand", 17.6912, 83.2185, "Visakhapatnam Region"),
        ("BS085", "Vizag NAD Junction Stop", 17.7450, 83.2510, "Visakhapatnam Region"),
        ("BS086", "Vizag Siripuram Circle Stop", 17.7210, 83.3180, "Visakhapatnam Region"),
        ("BS087", "Vizag RK Beach Bus Stop", 17.7120, 83.3280, "Visakhapatnam Region"),
        ("BS088", "Vizag Steel Plant Gate Stop", 17.6321, 83.1810, "Visakhapatnam Region"),
        ("BS089", "Vizag Simhachalam Bus Stand", 17.7681, 83.2420, "Visakhapatnam Region"),
        ("BS090", "Pendurthi Bus Stand", 17.7950, 83.2080, "Visakhapatnam Region"),
        ("BS091", "Bheemunipatnam (Bheemili) Beach Stop", 17.8912, 83.4510, "Visakhapatnam Region"),

        # --- UTTARANDHRA ---
        ("BS092", "Vizianagaram Central RTC Complex", 18.1132, 83.3981, "North Coastal AP"),
        ("BS093", "Vizianagaram Clock Tower Circle", 18.1180, 83.4020, "North Coastal AP"),
        ("BS094", "Bobbili Bus Stand", 18.5710, 83.3681, "North Coastal AP"),
        ("BS095", "Parvathipuram RTC Bus Stand", 18.7781, 83.4280, "North Coastal AP"),
        ("BS096", "Srikakulam Central RTC Complex", 18.2981, 83.8950, "North Coastal AP"),
        ("BS097", "Srikakulam 7 Road Junction", 18.3020, 83.8990, "North Coastal AP"),
        ("BS098", "Palasa Bus Terminal", 18.7712, 84.4150, "North Coastal AP"),
        ("BS099", "Tekkali Bus Stand", 18.6181, 84.2380, "North Coastal AP"),
        ("BS100", "Ichchapuram Border Bus Stand", 19.1123, 84.6920, "North Coastal AP")
    ]

    cursor.executemany(
        'INSERT INTO stops (stop_id, name, lat, lng, zone) VALUES (?, ?, ?, ?, ?)',
        real_ap_stops
    )

    routes_set = set()
    routes_data = []

    def add_r(src, tgt, dist, t_off, t_peak):
        if (src, tgt) not in routes_set:
            routes_set.add((src, tgt))
            routes_data.append((src, tgt, dist, t_off, t_peak))
        if (tgt, src) not in routes_set:
            routes_set.add((tgt, src))
            routes_data.append((tgt, src, dist, t_off, t_peak))

    # --- REAL-WORLD APSRTC & NATIONAL HIGHWAY NETWORK DEFINITIONS ---

    # 1. NH140 / NH71 Madanapalle - Tirupati Corridor
    add_r("BS001", "BS002", 6.0, 10.0, 15.0)   # Madanapalle -> Angallu
    add_r("BS001", "BS003", 3.0, 6.0, 10.0)    # Madanapalle -> BT College
    add_r("BS001", "BS004", 26.0, 45.0, 60.0)  # Madanapalle -> Horsley Hills
    add_r("BS001", "BS101", 56.0, 85.0, 115.0) # Madanapalle -> Pileru (NH140)
    add_r("BS101", "BS007", 57.0, 90.0, 120.0) # Pileru -> Tirupati (NH140)
    add_r("BS001", "BS005", 42.0, 65.0, 90.0)  # Madanapalle -> Punganur
    add_r("BS005", "BS006", 48.0, 75.0, 100.0) # Punganur -> Palamaner
    add_r("BS006", "BS023", 41.0, 60.0, 85.0)  # Palamaner -> Chittoor

    # 2. Tirupati Metro & Neighboring Highway Connections
    add_r("BS007", "BS008", 4.0, 8.0, 12.0)    # Tirupati Central -> Alipiri
    add_r("BS008", "BS009", 18.0, 45.0, 65.0)  # Alipiri -> Tirumala
    add_r("BS007", "BS010", 10.0, 18.0, 25.0)  # Tirupati -> Renigunta
    add_r("BS007", "BS011", 3.0, 6.0, 10.0)    # Tirupati -> SVU
    add_r("BS007", "BS012", 2.0, 5.0, 8.0)     # Tirupati -> Ramanuja Circle
    add_r("BS010", "BS013", 28.0, 40.0, 55.0)  # Renigunta -> Srikalahasti
    add_r("BS007", "BS014", 52.0, 80.0, 110.0) # Tirupati -> Puttur
    add_r("BS014", "BS015", 24.0, 35.0, 50.0)  # Puttur -> Nagari
    add_r("BS015", "BS022", 45.0, 65.0, 90.0)  # Nagari -> Tiruvallur
    add_r("BS022", "BS016", 48.0, 75.0, 110.0) # Tiruvallur -> Chennai CMBT

    # 3. Chennai Metro Corridors
    add_r("BS016", "BS017", 26.0, 45.0, 70.0)  # Koyambedu -> Kilambakkam
    add_r("BS016", "BS018", 12.0, 25.0, 40.0)  # Koyambedu -> Madhavaram
    add_r("BS016", "BS019", 10.0, 20.0, 35.0)  # Koyambedu -> Central Station
    add_r("BS016", "BS020", 12.0, 25.0, 40.0)  # Koyambedu -> Guindy
    add_r("BS016", "BS021", 18.0, 30.0, 50.0)  # Koyambedu -> Red Hills

    # 4. Chittoor & Rayalaseema Highway Networks
    add_r("BS023", "BS024", 2.0, 5.0, 8.0)     # Chittoor Central -> Collectorate
    add_r("BS023", "BS025", 11.0, 18.0, 25.0)  # Chittoor -> Kanipakam
    add_r("BS007", "BS023", 68.0, 105.0, 140.0)# Tirupati -> Chittoor (NH140)

    # 5. Kadapa & Rayalaseema Corridors
    add_r("BS101", "BS033", 52.0, 80.0, 110.0) # Pileru -> Rayachoty
    add_r("BS033", "BS026", 54.0, 85.0, 115.0) # Rayachoty -> Kadapa (NH40)
    add_r("BS026", "BS027", 2.0, 5.0, 8.0)     # Kadapa -> Seven Roads
    add_r("BS026", "BS028", 4.0, 8.0, 12.0)    # Kadapa -> RIMS
    add_r("BS026", "BS029", 52.0, 80.0, 110.0) # Kadapa -> Rajampet
    add_r("BS029", "BS013", 75.0, 115.0, 155.0)# Rajampet -> Srikalahasti
    add_r("BS026", "BS030", 58.0, 90.0, 120.0) # Kadapa -> Proddatur
    add_r("BS030", "BS031", 22.0, 35.0, 50.0)  # Proddatur -> Jammalamadugu
    add_r("BS026", "BS032", 72.0, 110.0, 150.0)# Kadapa -> Pulivendula

    # 6. Anantapur & Kurnool NH44 Highway Corridors
    add_r("BS036", "BS037", 68.0, 105.0, 140.0)# Hindupur -> Dharmavaram
    add_r("BS037", "BS034", 42.0, 65.0, 90.0)  # Dharmavaram -> Anantapur
    add_r("BS034", "BS035", 3.0, 6.0, 10.0)    # Anantapur -> Clock Tower
    add_r("BS034", "BS038", 68.0, 105.0, 140.0)# Anantapur -> Guntakal
    add_r("BS038", "BS042", 72.0, 110.0, 150.0)# Guntakal -> Adoni
    add_r("BS034", "BS043", 75.0, 115.0, 150.0)# Anantapur -> Dhone
    add_r("BS043", "BS039", 52.0, 80.0, 110.0) # Dhone -> Kurnool
    add_r("BS039", "BS040", 3.0, 6.0, 10.0)    # Kurnool -> Kondareddy Buruju
    add_r("BS039", "BS041", 78.0, 120.0, 160.0)# Kurnool -> Nandyal
    add_r("BS041", "BS026", 135.0, 200.0, 270.0)# Nandyal -> Kadapa (NH40)

    # 7. Nellore & South Coastal AP NH16 Corridors
    add_r("BS021", "BS048", 75.0, 115.0, 150.0)# Red Hills -> Sullurpeta
    add_r("BS048", "BS049", 18.0, 30.0, 45.0)  # Sullurpeta -> Sriharikota
    add_r("BS048", "BS046", 48.0, 75.0, 100.0) # Sullurpeta -> Gudur
    add_r("BS046", "BS044", 38.0, 60.0, 80.0)  # Gudur -> Nellore
    add_r("BS044", "BS045", 45.0, 70.0, 95.0)  # Nellore -> Atmakur
    add_r("BS044", "BS047", 55.0, 85.0, 115.0) # Nellore -> Kavali
    add_r("BS047", "BS050", 82.0, 125.0, 165.0)# Kavali -> Ongole (NH16)
    add_r("BS013", "BS046", 45.0, 70.0, 95.0)  # Srikalahasti -> Gudur

    # 8. Ongole & Guntur Corridors
    add_r("BS050", "BS051", 3.0, 6.0, 10.0)    # Ongole -> Trunk Road
    add_r("BS050", "BS054", 95.0, 145.0, 190.0)# Ongole -> Markapur
    add_r("BS050", "BS052", 52.0, 80.0, 110.0) # Ongole -> Chirala
    add_r("BS052", "BS053", 18.0, 30.0, 40.0)  # Chirala -> Bapatla
    add_r("BS053", "BS055", 55.0, 85.0, 115.0) # Bapatla -> Guntur
    add_r("BS055", "BS056", 4.0, 8.0, 12.0)    # Guntur -> Collectorate
    add_r("BS055", "BS058", 48.0, 75.0, 100.0) # Guntur -> Narasaraopet
    add_r("BS055", "BS059", 32.0, 50.0, 70.0)  # Guntur -> Tenali
    add_r("BS055", "BS060", 22.0, 35.0, 50.0)  # Guntur -> Mangalagiri
    add_r("BS060", "BS061", 12.0, 20.0, 30.0)  # Mangalagiri -> Vijayawada PNBS

    # 9. Vijayawada Capital Metro & Surrounding Corridors
    add_r("BS061", "BS062", 4.0, 8.0, 12.0)    # PNBS -> Benz Circle
    add_r("BS062", "BS063", 5.0, 10.0, 15.0)   # Benz Circle -> Ramavarappadu
    add_r("BS061", "BS064", 3.0, 6.0, 10.0)    # PNBS -> Railway Station
    add_r("BS061", "BS065", 2.0, 5.0, 8.0)     # PNBS -> Old Bus Stand
    add_r("BS061", "BS057", 22.0, 35.0, 50.0)  # Vijayawada -> Amaravati Secretariat
    add_r("BS061", "BS066", 20.0, 35.0, 50.0)  # Vijayawada -> Gannavaram Airport
    add_r("BS066", "BS067", 42.0, 65.0, 90.0)  # Gannavaram -> Nuzvid
    add_r("BS061", "BS068", 42.0, 65.0, 90.0)  # Vijayawada -> Gudivada
    add_r("BS068", "BS069", 35.0, 55.0, 75.0)  # Gudivada -> Machilipatnam

    # 10. Godavari Region & NH16 Highways
    add_r("BS061", "BS070", 62.0, 95.0, 130.0) # Vijayawada -> Eluru (NH16)
    add_r("BS070", "BS071", 52.0, 80.0, 110.0) # Eluru -> Tadepalligudem
    add_r("BS071", "BS072", 22.0, 35.0, 50.0)  # Tadepalligudem -> Tanuku
    add_r("BS072", "BS073", 42.0, 65.0, 90.0)  # Tanuku -> Rajahmundry RTC Complex
    add_r("BS073", "BS074", 3.0, 6.0, 10.0)    # Rajahmundry Complex -> Kotipalli Stand
    add_r("BS073", "BS075", 35.0, 55.0, 75.0)  # Rajahmundry -> Ravulapalem
    add_r("BS075", "BS076", 38.0, 60.0, 80.0)  # Ravulapalem -> Amalapuram
    add_r("BS073", "BS079", 45.0, 70.0, 95.0)  # Rajahmundry -> Peddapuram
    add_r("BS079", "BS077", 18.0, 30.0, 45.0)  # Peddapuram -> Kakinada
    add_r("BS077", "BS078", 3.0, 6.0, 10.0)    # Kakinada -> Bhanugudi
    add_r("BS077", "BS080", 65.0, 100.0, 135.0)# Kakinada -> Tuni

    # 11. Visakhapatnam & Uttarandhra Corridors
    add_r("BS080", "BS081", 52.0, 80.0, 110.0) # Tuni -> Anakapalle (NH16)
    add_r("BS081", "BS084", 25.0, 40.0, 60.0)  # Anakapalle -> Gajuwaka
    add_r("BS084", "BS082", 16.0, 30.0, 45.0)  # Gajuwaka -> Vizag Dwaraka RTC Complex
    add_r("BS082", "BS083", 4.0, 8.0, 15.0)    # Vizag Complex -> Maddilapalem
    add_r("BS082", "BS085", 6.0, 12.0, 20.0)   # Vizag Complex -> NAD Junction
    add_r("BS082", "BS086", 3.0, 6.0, 10.0)    # Vizag Complex -> Siripuram
    add_r("BS082", "BS087", 4.0, 8.0, 15.0)    # Vizag Complex -> RK Beach
    add_r("BS084", "BS088", 5.0, 10.0, 18.0)   # Gajuwaka -> Steel Plant Gate
    add_r("BS085", "BS089", 8.0, 15.0, 25.0)   # NAD -> Simhachalam
    add_r("BS085", "BS090", 12.0, 22.0, 35.0)  # NAD -> Pendurthi
    add_r("BS083", "BS091", 32.0, 50.0, 75.0)  # Maddilapalem -> Bheemili Beach
    add_r("BS091", "BS092", 38.0, 60.0, 85.0)  # Bheemili -> Vizianagaram
    add_r("BS082", "BS092", 58.0, 90.0, 125.0) # Vizag Complex -> Vizianagaram (NH16)
    add_r("BS092", "BS093", 3.0, 6.0, 10.0)    # Vizianagaram -> Clock Tower
    add_r("BS092", "BS094", 55.0, 85.0, 115.0) # Vizianagaram -> Bobbili
    add_r("BS094", "BS095", 35.0, 55.0, 75.0)  # Bobbili -> Parvathipuram
    add_r("BS092", "BS096", 58.0, 90.0, 125.0) # Vizianagaram -> Srikakulam (NH16)
    add_r("BS096", "BS097", 3.0, 6.0, 10.0)    # Srikakulam -> 7 Road Junction
    add_r("BS096", "BS099", 52.0, 80.0, 110.0) # Srikakulam -> Tekkali
    add_r("BS099", "BS098", 28.0, 45.0, 60.0)  # Tekkali -> Palasa
    add_r("BS098", "BS100", 55.0, 85.0, 115.0) # Palasa -> Ichchapuram

    # 12. Cross-Regional Connectors (Interstate & State Arterials)
    add_r("BS039", "BS054", 145.0, 220.0, 290.0) # Kurnool -> Markapur
    add_r("BS054", "BS055", 125.0, 190.0, 250.0) # Markapur -> Guntur
    add_r("BS026", "BS044", 175.0, 260.0, 340.0) # Kadapa -> Nellore

    cursor.executemany(
        'INSERT INTO routes (source_stop_id, target_stop_id, distance_km, travel_time_min, peak_travel_time_min) VALUES (?, ?, ?, ?, ?)',
        routes_data
    )

    conn.commit()
    conn.close()
    return len(real_ap_stops), len(routes_data)

if __name__ == '__main__':
    init_db()
    n_stops, n_routes = seed_database()
    print(f"Database initialized. Seeded {n_stops} AP stops and {n_routes} real-world APSRTC state highway routes.")
