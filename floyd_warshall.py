import time
import datetime
import math
from collections import defaultdict, deque

INF = float('inf')

def run_floyd_warshall(stops, routes, time_mode='distance', disabled_stops=None, disabled_routes=None):
    """
    Executes Floyd-Warshall O(V^3) algorithm on graph defined by stops and routes.
    """
    if disabled_stops is None:
        disabled_stops = set()
    if disabled_routes is None:
        disabled_routes = set()
        
    active_stops = [s for s in stops if s['stop_id'] not in disabled_stops and s.get('active', 1) == 1]
    N = len(active_stops)
    
    stop_id_map = {s['stop_id']: idx for idx, s in enumerate(active_stops)}
    idx_to_id = {idx: s['stop_id'] for idx, s in enumerate(active_stops)}
    stops_dict = {s['stop_id']: s for s in active_stops}
    
    D = [[INF] * N for _ in range(N)]
    P = [[None] * N for _ in range(N)]
    
    for i in range(N):
        D[i][i] = 0.0
        P[i][i] = i
        
    for r in routes:
        src = r['source_stop_id']
        tgt = r['target_stop_id']
        if r.get('active', 1) == 0:
            continue
        if src in disabled_stops or tgt in disabled_stops:
            continue
        if (src, tgt) in disabled_routes:
            continue
            
        if src in stop_id_map and tgt in stop_id_map:
            u = stop_id_map[src]
            v = stop_id_map[tgt]
            
            if time_mode == 'peak':
                weight = float(r.get('peak_travel_time_min', r['travel_time_min']))
            elif time_mode == 'off_peak':
                weight = float(r.get('travel_time_min', r['distance_km']))
            else:
                weight = float(r['distance_km'])
                
            if weight < D[u][v]:
                D[u][v] = weight
                P[u][v] = v
                
    start_time = time.perf_counter()
    comp_timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    for k in range(N):
        for i in range(N):
            for j in range(N):
                if D[i][k] != INF and D[k][j] != INF:
                    new_dist = D[i][k] + D[k][j]
                    if new_dist < D[i][j]:
                        D[i][j] = new_dist
                        P[i][j] = P[i][k]
                        
    end_time = time.perf_counter()
    exec_time_ms = round((end_time - start_time) * 1000, 3)
    
    return {
        'D': D,
        'P': P,
        'N': N,
        'stop_id_map': stop_id_map,
        'idx_to_id': idx_to_id,
        'stops_dict': stops_dict,
        'active_stops': active_stops,
        'exec_time_ms': exec_time_ms,
        'timestamp': comp_timestamp,
        'time_mode': time_mode
    }

def reconstruct_path(src_id, tgt_id, fw_result):
    """Reconstructs shortest path nodes, cumulative distances, and travel times."""
    stop_id_map = fw_result['stop_id_map']
    idx_to_id = fw_result['idx_to_id']
    stops_dict = fw_result['stops_dict']
    D = fw_result['D']
    P = fw_result['P']
    
    if src_id not in stop_id_map or tgt_id not in stop_id_map:
        return {'reachable': False, 'path': [], 'total_distance': None, 'reason': 'Stop not in active network'}
        
    u = stop_id_map[src_id]
    v = stop_id_map[tgt_id]
    
    if D[u][v] == INF:
        return {'reachable': False, 'path': [], 'total_distance': None, 'reason': 'No route connecting source and destination'}
        
    path_indices = [u]
    curr = u
    while curr != v:
        nxt = P[curr][v]
        if nxt is None or nxt in path_indices:
            break
        path_indices.append(nxt)
        curr = nxt
        
    path_stops = [stops_dict[idx_to_id[idx]] for idx in path_indices]
    total_cost = round(D[u][v], 2)

    # Estimate travel time (~2.0 min per km)
    est_time = round(total_cost * 2.0, 1) if fw_result['time_mode'] == 'distance' else total_cost
    
    return {
        'reachable': True,
        'path': path_stops,
        'hop_count': len(path_stops),
        'total_cost': total_cost,
        'estimated_time_min': est_time,
        'cost_unit': 'min' if fw_result['time_mode'] in ['peak', 'off_peak'] else 'km'
    }

def compute_network_analytics(fw_result, routes):
    """Computes graph metrics, degree centrality, and top hubs."""
    D = fw_result['D']
    N = fw_result['N']
    idx_to_id = fw_result['idx_to_id']
    stops_dict = fw_result['stops_dict']
    
    reachable_pairs = 0
    total_possible_pairs = N * (N - 1) if N > 1 else 1
    total_dist_sum = 0.0
    max_dist = 0.0
    
    all_shortest_paths = []
    
    for i in range(N):
        for j in range(N):
            if i != j:
                val = D[i][j]
                if val != INF:
                    reachable_pairs += 1
                    total_dist_sum += val
                    if val > max_dist:
                        max_dist = val
                    all_shortest_paths.append({
                        'source': stops_dict[idx_to_id[i]]['name'],
                        'source_id': idx_to_id[i],
                        'target': stops_dict[idx_to_id[j]]['name'],
                        'target_id': idx_to_id[j],
                        'distance': round(val, 2)
                    })
                    
    connectivity_pct = round((reachable_pairs / total_possible_pairs) * 100, 2) if total_possible_pairs > 0 else 0
    avg_shortest_dist = round(total_dist_sum / reachable_pairs, 2) if reachable_pairs > 0 else 0
    network_diameter = round(max_dist, 2) if max_dist > 0 else 0
    
    # Calculate degree centrality
    in_degree = defaultdict(int)
    out_degree = defaultdict(int)
    for r in routes:
        if r.get('active', 1) == 1:
            out_degree[r['source_stop_id']] += 1
            in_degree[r['target_stop_id']] += 1
            
    degree_centrality = []
    for s_id, s_obj in stops_dict.items():
        total_deg = in_degree[s_id] + out_degree[s_id]
        degree_centrality.append({
            'stop_id': s_id,
            'name': s_obj['name'],
            'zone': s_obj['zone'],
            'in_degree': in_degree[s_id],
            'out_degree': out_degree[s_id],
            'total_degree': total_deg
        })
        
    degree_centrality.sort(key=lambda x: x['total_degree'], reverse=True)
    top_5_hubs = degree_centrality[:5]
    top_hubs = degree_centrality[:10]
    isolated_stops = [s for s in degree_centrality if s['total_degree'] == 0]
    
    all_shortest_paths.sort(key=lambda x: x['distance'])
    top_10_shortest = all_shortest_paths[:10]
    top_10_longest = sorted(all_shortest_paths, key=lambda x: x['distance'], reverse=True)[:10]
    
    # Connected Components
    adj = defaultdict(set)
    for r in routes:
        if r.get('active', 1) == 1 and r['source_stop_id'] in fw_result['stop_id_map'] and r['target_stop_id'] in fw_result['stop_id_map']:
            adj[r['source_stop_id']].add(r['target_stop_id'])
            adj[r['target_stop_id']].add(r['source_stop_id'])
            
    visited = set()
    components = []
    
    for s_id in stops_dict:
        if s_id not in visited:
            comp = []
            queue = deque([s_id])
            visited.add(s_id)
            while queue:
                node = queue.popleft()
                comp.append(stops_dict[node])
                for nbr in adj[node]:
                    if nbr not in visited:
                        visited.add(nbr)
                        queue.append(nbr)
            components.append(comp)
            
    return {
        'total_stops': N,
        'total_routes': len([r for r in routes if r.get('active', 1) == 1]),
        'connectivity_pct': connectivity_pct,
        'reachable_pairs': reachable_pairs,
        'total_possible_pairs': total_possible_pairs,
        'avg_shortest_dist': avg_shortest_dist,
        'network_diameter': network_diameter,
        'exec_time_ms': fw_result['exec_time_ms'],
        'timestamp': fw_result['timestamp'],
        'top_5_hubs': top_5_hubs,
        'top_hubs': top_hubs,
        'isolated_stops': isolated_stops,
        'top_10_shortest': top_10_shortest,
        'top_10_longest': top_10_longest,
        'num_components': len(components),
        'components_summary': [{'component_id': idx+1, 'size': len(c), 'sample_stop': c[0]['name']} for idx, c in enumerate(components)]
    }
