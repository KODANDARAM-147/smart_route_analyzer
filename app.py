from flask import Flask, request, jsonify, send_from_directory, session, make_response
from flask_cors import CORS
import json
import csv
import io
import os
import werkzeug.security
import socket
import subprocess
import threading
import time
import re
from waitress import serve
from database import init_db, get_db_connection, seed_database
from floyd_warshall import run_floyd_warshall, reconstruct_path, compute_network_analytics, INF

app = Flask(__name__, static_folder='static', static_url_path='')
app.secret_key = 'smart_bus_route_analyzer_secret_key_kodanda_2026'

CORS(app, supports_credentials=True)

init_db()

@app.after_request
def add_tunnel_headers(response):
    response.headers['Bypass-Tunnel-Reminder'] = 'true'
    response.headers['ngrok-skip-browser-warning'] = 'true'
    response.headers['Access-Control-Allow-Origin'] = request.headers.get('Origin', '*')
    response.headers['Access-Control-Allow-Credentials'] = 'true'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, Bypass-Tunnel-Reminder, ngrok-skip-browser-warning'
    return response

def get_local_ip_addresses():
    ip_list = []
    try:
        hostname = socket.gethostname()
        for ip in socket.gethostbyname_ex(hostname)[2]:
            if not ip.startswith("127."):
                ip_list.append(ip)
    except Exception:
        pass
    if not ip_list:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip_list.append(s.getsockname()[0])
            s.close()
        except Exception:
            pass
    return ip_list

def load_graph_data():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    stops_rows = cursor.execute('SELECT * FROM stops WHERE active = 1 ORDER BY stop_id').fetchall()
    stops = [dict(s) for s in stops_rows]
    
    routes_rows = cursor.execute('SELECT * FROM routes WHERE active = 1').fetchall()
    routes = [dict(r) for r in routes_rows]
    
    conn.close()
    return stops, routes

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    user = cursor.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()

    if not user or not werkzeug.security.check_password_hash(user['password_hash'], password):
        return jsonify({'error': 'Invalid username or password'}), 401

    session['username'] = user['username']
    session['role'] = user['role']

    full_name = user['full_name'] if ('full_name' in user.keys() and user['full_name']) else user['username']

    return jsonify({
        'status': 'success',
        'user': {
            'username': user['username'],
            'full_name': full_name,
            'role': user['role']
        }
    })

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    full_name = data.get('full_name', '').strip() or username

    if not username or not password:
        return jsonify({'error': 'Username and password are required for profile creation'}), 400

    if len(username) < 3:
        return jsonify({'error': 'Username must be at least 3 characters long'}), 400

    if len(password) < 4:
        return jsonify({'error': 'Password must be at least 4 characters long'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    existing = cursor.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({'error': 'Username is already taken. Please choose another username.'}), 400

    pass_hash = werkzeug.security.generate_password_hash(password)
    cursor.execute(
        'INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)',
        (username, pass_hash, full_name, 'user')
    )
    conn.commit()
    conn.close()

    session['username'] = username
    session['role'] = 'user'

    return jsonify({
        'status': 'success',
        'message': 'Profile created successfully!',
        'user': {
            'username': username,
            'full_name': full_name,
            'role': 'user'
        }
    }), 201

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'status': 'success', 'message': 'Logged out successfully.'})

@app.route('/api/me', methods=['GET'])
def get_current_user():
    if 'username' in session:
        conn = get_db_connection()
        cursor = conn.cursor()
        u = cursor.execute('SELECT username, full_name, role FROM users WHERE username = ?', (session['username'],)).fetchone()
        conn.close()
        if u:
            full_name = u['full_name'] if ('full_name' in u.keys() and u['full_name']) else u['username']
            return jsonify({'logged_in': True, 'username': u['username'], 'full_name': full_name, 'role': u['role']})
    return jsonify({'logged_in': False, 'role': 'guest'})

@app.route('/api/seed', methods=['POST'])
def seed():
    if session.get('role') != 'admin':
        return jsonify({'error': 'Admin privileges required'}), 403
    try:
        n_stops, n_routes = seed_database()
        return jsonify({
            'status': 'success',
            'message': f'Database seeded with {n_stops} real AP bus stops and {n_routes} real APSRTC routes.',
            'stops_count': n_stops,
            'routes_count': n_routes
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/stops', methods=['GET', 'POST'])
def handle_stops():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'GET':
        stops_rows = cursor.execute('SELECT * FROM stops ORDER BY stop_id').fetchall()
        conn.close()
        return jsonify([dict(s) for s in stops_rows])
        
    elif request.method == 'POST':
        if session.get('role') != 'admin':
            conn.close()
            return jsonify({'error': 'Admin privileges required'}), 403
            
        data = request.json or {}
        stop_id = data.get('stop_id', '').strip()
        name = data.get('name', '').strip()
        lat = data.get('lat')
        lng = data.get('lng')
        zone = data.get('zone', 'Madanapalle & Chittoor').strip()
        
        if not stop_id or not name or lat is None or lng is None:
            conn.close()
            return jsonify({'error': 'stop_id, name, lat, and lng are required'}), 400
            
        try:
            cursor.execute(
                'INSERT INTO stops (stop_id, name, lat, lng, zone) VALUES (?, ?, ?, ?, ?)',
                (stop_id, name, float(lat), float(lng), zone)
            )
            conn.commit()
            conn.close()
            return jsonify({'status': 'success', 'message': f'Bus stop {stop_id} added.'}), 201
        except Exception as e:
            conn.close()
            return jsonify({'error': f'Failed to add stop: {str(e)}'}), 400

@app.route('/api/stops/<stop_id>', methods=['PUT', 'DELETE'])
def manage_stop(stop_id):
    if session.get('role') != 'admin':
        return jsonify({'error': 'Admin privileges required'}), 403
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'PUT':
        data = request.json or {}
        name = data.get('name')
        lat = data.get('lat')
        lng = data.get('lng')
        zone = data.get('zone')
        
        updates = []
        params = []
        if name is not None:
            updates.append('name = ?')
            params.append(name)
        if lat is not None:
            updates.append('lat = ?')
            params.append(float(lat))
        if lng is not None:
            updates.append('lng = ?')
            params.append(float(lng))
        if zone is not None:
            updates.append('zone = ?')
            params.append(zone)
            
        if not updates:
            conn.close()
            return jsonify({'error': 'No fields provided'}), 400
            
        params.append(stop_id)
        cursor.execute(f"UPDATE stops SET {', '.join(updates)} WHERE stop_id = ?", params)
        conn.commit()
        conn.close()
        return jsonify({'status': 'success', 'message': f'Stop {stop_id} updated.'})
        
    elif request.method == 'DELETE':
        cursor.execute('DELETE FROM stops WHERE stop_id = ?', (stop_id,))
        cursor.execute('DELETE FROM routes WHERE source_stop_id = ? OR target_stop_id = ?', (stop_id, stop_id))
        conn.commit()
        conn.close()
        return jsonify({'status': 'success', 'message': f'Stop {stop_id} deleted.'})

@app.route('/api/routes', methods=['GET', 'POST'])
def handle_routes():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'GET':
        routes_rows = cursor.execute('''
            SELECT r.*, s1.name as source_name, s2.name as target_name 
            FROM routes r
            JOIN stops s1 ON r.source_stop_id = s1.stop_id
            JOIN stops s2 ON r.target_stop_id = s2.stop_id
            ORDER BY r.id DESC
        ''').fetchall()
        conn.close()
        return jsonify([dict(r) for r in routes_rows])
        
    elif request.method == 'POST':
        if session.get('role') != 'admin':
            conn.close()
            return jsonify({'error': 'Admin privileges required'}), 403
            
        data = request.json or {}
        src = data.get('source_stop_id', '').strip()
        tgt = data.get('target_stop_id', '').strip()
        dist = data.get('distance_km')
        travel_time = data.get('travel_time_min')
        peak_time = data.get('peak_travel_time_min')
        
        if not src or not tgt or dist is None:
            conn.close()
            return jsonify({'error': 'source_stop_id, target_stop_id, and distance_km required'}), 400
            
        dist = float(dist)
        if dist <= 0:
            conn.close()
            return jsonify({'error': 'distance_km must be positive'}), 400
            
        if travel_time is None:
            travel_time = round(dist * 1.6, 1)
        else:
            travel_time = float(travel_time)
            
        if peak_time is None:
            peak_time = round(travel_time * 1.4, 1)
        else:
            peak_time = float(peak_time)
            
        try:
            cursor.execute(
                'INSERT INTO routes (source_stop_id, target_stop_id, distance_km, travel_time_min, peak_travel_time_min) VALUES (?, ?, ?, ?, ?)',
                (src, tgt, dist, travel_time, peak_time)
            )
            conn.commit()
            conn.close()
            return jsonify({'status': 'success', 'message': f'Route from {src} to {tgt} created.'}), 201
        except Exception as e:
            conn.close()
            return jsonify({'error': f'Failed to create route: {str(e)}'}), 400

@app.route('/api/routes/<int:route_id>', methods=['PUT', 'DELETE'])
def manage_route(route_id):
    if session.get('role') != 'admin':
        return jsonify({'error': 'Admin privileges required'}), 403
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'PUT':
        data = request.json or {}
        dist = data.get('distance_km')
        travel_time = data.get('travel_time_min')
        peak_time = data.get('peak_travel_time_min')
        
        updates = []
        params = []
        if dist is not None:
            updates.append('distance_km = ?')
            params.append(float(dist))
        if travel_time is not None:
            updates.append('travel_time_min = ?')
            params.append(float(travel_time))
        if peak_time is not None:
            updates.append('peak_travel_time_min = ?')
            params.append(float(peak_time))
            
        if not updates:
            conn.close()
            return jsonify({'error': 'No fields to update'}), 400
            
        params.append(route_id)
        cursor.execute(f"UPDATE routes SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()
        conn.close()
        return jsonify({'status': 'success', 'message': f'Route {route_id} updated.'})
        
    elif request.method == 'DELETE':
        cursor.execute('DELETE FROM routes WHERE id = ?', (route_id,))
        conn.commit()
        conn.close()
        return jsonify({'status': 'success', 'message': f'Route {route_id} deleted.'})

@app.route('/api/matrix', methods=['GET'])
def get_distance_matrix():
    time_mode = request.args.get('time_mode', 'distance')
    stops, routes = load_graph_data()
    
    if not stops:
        return jsonify({'error': 'No bus stops in database. Seed database.'}), 400
        
    fw_res = run_floyd_warshall(stops, routes, time_mode=time_mode)
    analytics = compute_network_analytics(fw_res, routes)
    
    N = fw_res['N']
    D_serializable = []
    for i in range(N):
        row = []
        for j in range(N):
            val = fw_res['D'][i][j]
            row.append(None if val == INF else round(val, 2))
        D_serializable.append(row)
        
    return jsonify({
        'matrix': D_serializable,
        'stops': fw_res['active_stops'],
        'idx_to_id': fw_res['idx_to_id'],
        'stop_id_map': fw_res['stop_id_map'],
        'exec_time_ms': fw_res['exec_time_ms'],
        'timestamp': fw_res['timestamp'],
        'analytics': analytics
    })

@app.route('/api/route-finder', methods=['POST'])
def route_finder():
    data = request.json or {}
    source = data.get('source')
    destination = data.get('destination')
    intermediates = data.get('intermediates', [])
    time_mode = data.get('time_mode', 'distance')
    
    if not source or not destination:
        return jsonify({'error': 'source and destination are required'}), 400
        
    stops, routes = load_graph_data()
    fw_res = run_floyd_warshall(stops, routes, time_mode=time_mode)
    
    waypoints = [source] + [i for i in intermediates if i and i != source and i != destination] + [destination]
    
    combined_path = []
    total_cost = 0.0
    is_reachable = True
    
    for i in range(len(waypoints) - 1):
        src_id = waypoints[i]
        tgt_id = waypoints[i+1]
        sub_res = reconstruct_path(src_id, tgt_id, fw_res)
        
        if not sub_res['reachable']:
            is_reachable = False
            break
            
        if combined_path:
            combined_path.extend(sub_res['path'][1:])
        else:
            combined_path.extend(sub_res['path'])
            
        total_cost += sub_res['total_cost']
        
    cost_unit = 'min' if time_mode in ['peak', 'off_peak'] else 'km'
    
    # Calculate physical road distance in km regardless of time_mode
    physical_distance_km = 0.0
    if is_reachable and combined_path:
        for k in range(len(combined_path) - 1):
            sa = combined_path[k]['stop_id']
            sb = combined_path[k+1]['stop_id']
            r_edge = next((r for r in routes if (r['source_stop_id'] == sa and r['target_stop_id'] == sb) or (r['source_stop_id'] == sb and r['target_stop_id'] == sa)), None)
            if r_edge:
                physical_distance_km += r_edge['distance_km']
            else:
                physical_distance_km += 25.0

    physical_distance_km = round(physical_distance_km, 1)

    if time_mode == 'distance':
        est_time_min = round(physical_distance_km * 1.6, 1)
        display_cost = physical_distance_km
    else:
        est_time_min = round(total_cost, 1)
        display_cost = round(total_cost, 1)
    
    # Algorithmic Reasoning & Candidate Comparison
    src_obj = next((s for s in stops if s['stop_id'] == source), None)
    dst_obj = next((s for s in stops if s['stop_id'] == destination), None)
    src_name = src_obj['name'] if src_obj else source
    dst_name = dst_obj['name'] if dst_obj else destination

    algorithm_rationale = ""
    if is_reachable:
        mode_label = "Distance (km)" if time_mode == 'distance' else ("Off-Peak Travel Time (min)" if time_mode == 'off_peak' else "Peak Traffic Travel Time (min)")
        if len(combined_path) == 2:
            algorithm_rationale = f"Floyd-Warshall evaluated all 101 AP network node paths O(V³) under '{mode_label}' optimization and selected the direct APSRTC highway corridor between {src_name} and {dst_name} ({display_cost} {cost_unit}). Physical road distance is {physical_distance_km} km."
        else:
            intermediate_names = " ➔ ".join([s['name'] for s in combined_path[1:-1]])
            algorithm_rationale = f"Floyd-Warshall evaluated all 101 AP network node paths O(V³) under '{mode_label}' optimization and selected the APSRTC highway corridor via {intermediate_names} ({display_cost} {cost_unit}) because it minimizes total edge weight compared to longer detour routes. Physical road distance is {physical_distance_km} km."

    if is_reachable:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO query_history (source_stop_id, target_stop_id, distance_km, path_json) VALUES (?, ?, ?, ?)',
            (source, destination, physical_distance_km, json.dumps([s['stop_id'] for s in combined_path]))
        )
        conn.commit()
        conn.close()
        
    return jsonify({
        'reachable': is_reachable,
        'path': combined_path if is_reachable else [],
        'hop_count': len(combined_path),
        'total_cost': display_cost if is_reachable else None,
        'physical_distance_km': physical_distance_km if is_reachable else None,
        'estimated_time_min': est_time_min,
        'cost_unit': cost_unit,
        'time_mode': time_mode,
        'waypoints': waypoints,
        'algorithm_rationale': algorithm_rationale,
        'exec_time_ms': fw_res['exec_time_ms'],
        'timestamp': fw_res['timestamp']
    })

@app.route('/api/analytics', methods=['GET'])
def get_analytics():
    stops, routes = load_graph_data()
    if not stops:
        return jsonify({'error': 'No bus stops available'}), 400
        
    fw_res = run_floyd_warshall(stops, routes, time_mode='distance')
    analytics = compute_network_analytics(fw_res, routes)
    return jsonify(analytics)

@app.route('/api/what-if', methods=['POST'])
def what_if_analysis():
    data = request.json or {}
    disabled_stops = set(data.get('disabled_stops', []))
    disabled_routes = set(tuple(r) for r in data.get('disabled_routes', []))
    added_routes = data.get('added_routes', [])
    time_mode = data.get('time_mode', 'distance')
    
    stops, routes = load_graph_data()
    
    baseline_fw = run_floyd_warshall(stops, routes, time_mode=time_mode)
    baseline_analytics = compute_network_analytics(baseline_fw, routes)
    
    simulated_routes = list(routes)
    for ar in added_routes:
        simulated_routes.append({
            'source_stop_id': ar['source_stop_id'],
            'target_stop_id': ar['target_stop_id'],
            'distance_km': float(ar.get('distance_km', 15.0)),
            'travel_time_min': float(ar.get('travel_time_min', 24.0)),
            'peak_travel_time_min': float(ar.get('peak_travel_time_min', 35.0)),
            'active': 1
        })
        
    sim_fw = run_floyd_warshall(
        stops, simulated_routes, 
        time_mode=time_mode, 
        disabled_stops=disabled_stops, 
        disabled_routes=disabled_routes
    )
    sim_analytics = compute_network_analytics(sim_fw, simulated_routes)
    
    return jsonify({
        'baseline': baseline_analytics,
        'simulated': sim_analytics,
        'deltas': {
            'connectivity_pct': round(sim_analytics['connectivity_pct'] - baseline_analytics['connectivity_pct'], 2),
            'avg_shortest_dist': round(sim_analytics['avg_shortest_dist'] - baseline_analytics['avg_shortest_dist'], 2),
            'network_diameter': round(sim_analytics['network_diameter'] - baseline_analytics['network_diameter'], 2),
            'reachable_pairs': sim_analytics['reachable_pairs'] - baseline_analytics['reachable_pairs']
        }
    })

@app.route('/api/import', methods=['POST'])
def import_data():
    if session.get('role') != 'admin':
        return jsonify({'error': 'Admin privileges required'}), 403
        
    if 'file' not in request.files and not request.json:
        return jsonify({'error': 'No file or JSON data provided'}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    stops_added = 0
    routes_added = 0
    
    if request.files and 'file' in request.files:
        file = request.files['file']
        filename = file.filename.lower()
        content = file.read().decode('utf-8')
        
        if filename.endswith('.json'):
            data = json.loads(content)
            stops_list = data.get('stops', [])
            routes_list = data.get('routes', [])
        elif filename.endswith('.csv'):
            reader = csv.DictReader(io.StringIO(content))
            stops_list = []
            routes_list = []
            for row in reader:
                if 'stop_id' in row:
                    stops_list.append(row)
                elif 'source_stop_id' in row:
                    routes_list.append(row)
        else:
            conn.close()
            return jsonify({'error': 'Unsupported file format'}), 400
    else:
        data = request.json
        stops_list = data.get('stops', [])
        routes_list = data.get('routes', [])
        
    for s in stops_list:
        try:
            cursor.execute(
                'INSERT OR REPLACE INTO stops (stop_id, name, lat, lng, zone) VALUES (?, ?, ?, ?, ?)',
                (s['stop_id'], s['name'], float(s['lat']), float(s['lng']), s.get('zone', 'General'))
            )
            stops_added += 1
        except Exception:
            pass
            
    for r in routes_list:
        try:
            cursor.execute(
                'INSERT OR REPLACE INTO routes (source_stop_id, target_stop_id, distance_km, travel_time_min, peak_travel_time_min) VALUES (?, ?, ?, ?, ?)',
                (r['source_stop_id'], r['target_stop_id'], float(r['distance_km']), float(r.get('travel_time_min', 15.0)), float(r.get('peak_travel_time_min', 25.0)))
            )
            routes_added += 1
        except Exception:
            pass
            
    conn.commit()
    conn.close()
    return jsonify({
        'status': 'success',
        'message': f'Imported {stops_added} stops and {routes_added} routes.'
    })

@app.route('/api/export/<format_type>', methods=['GET'])
def export_data(format_type):
    stops, routes = load_graph_data()
    
    if format_type == 'json':
        return jsonify({
            'stops': stops,
            'routes': routes
        })
    elif format_type == 'csv':
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['TYPE', 'STOP_ID / SRC', 'NAME / TGT', 'LAT / DIST_KM', 'LNG / TIME_MIN', 'ZONE / PEAK_MIN'])
        for s in stops:
            writer.writerow(['STOP', s['stop_id'], s['name'], s['lat'], s['lng'], s['zone']])
        for r in routes:
            writer.writerow(['ROUTE', r['source_stop_id'], r['target_stop_id'], r['distance_km'], r['travel_time_min'], r['peak_travel_time_min']])
            
        return output.getvalue(), 200, {
            'Content-Type': 'text/csv',
            'Content-Disposition': 'attachment; filename="smart_bus_network_export.csv"'
        }
    else:
        return jsonify({'error': 'Invalid format'}), 400

def start_cloudflare_tunnel():
    exe_path = os.path.abspath('cloudflared.exe')
    if os.path.exists(exe_path):
        while True:
            try:
                proc = subprocess.Popen(
                    [exe_path, 'tunnel', '--url', 'http://127.0.0.1:5000'],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding='utf-8',
                    errors='ignore'
                )
                for line in iter(proc.stdout.readline, ''):
                    if 'trycloudflare.com' in line:
                        match = re.search(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com', line)
                        if match:
                            cf_url = match.group(0)
                            print("\n" + "*"*65)
                            print("DIRECT HIGH-SPEED CLOUDFLARE PUBLIC MOBILE URL:")
                            print(f"   👉  {cf_url}")
                            print("   (Zero host IP screens, 0% Bad Gateway errors, Instant loading)")
                            print("*"*65 + "\n")
                proc.wait()
            except Exception as e:
                print("Cloudflare tunnel restart notice:", e)
            time.sleep(3)

if __name__ == '__main__':
    stops, routes = load_graph_data()
    if len(routes) < 150:
        print("Seeding database with 101 AP Stops and real-world APSRTC State Highway routes...")
        seed_database()
        
    local_ips = get_local_ip_addresses()
    port = int(os.environ.get('PORT', 5000))
    print("\n" + "="*65)
    print("SMART BUS STOP CONNECTIVITY ANALYZER - HIGH CONCURRENCY SERVER")
    print(f"Binds to Port: {port}")
    print("="*65 + "\n")

    if os.environ.get('PORT'):
        # Cloud Hosting mode (Render / Railway / Heroku)
        serve(app, host='0.0.0.0', port=port, threads=100, connection_limit=500, backlog=1024)
    else:
        # Local development mode with Cloudflare tunnel
        threading.Thread(target=start_cloudflare_tunnel, daemon=True).start()
        serve(app, host='0.0.0.0', port=port, threads=100, connection_limit=500, backlog=1024)
