import math

EARTH_MI = 3958.7613


def haversine(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, [a[0], a[1], b[0], b[1]])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_MI * math.asin(math.sqrt(h))


def cumulative_miles(pts):
    cum = [0.0]
    for i in range(1, len(pts)):
        cum.append(cum[-1] + haversine(pts[i - 1], pts[i]))
    return cum


def project_point(pts, cum, p):
    """Project (lat,lon) onto polyline. Returns (mile, offset_miles, snapped_latlon)."""
    coslat = math.cos(math.radians(p[0])) or 1e-9
    px, py = p[1] * coslat, p[0]
    best_mile, best_d2, best_pt = 0.0, 1e18, pts[0]
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ax, ay = a[1] * coslat, a[0]
        bx, by = b[1] * coslat, b[0]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        qx, qy = ax + t * dx, ay + t * dy
        d2 = (px - qx) ** 2 + (py - qy) ** 2
        if d2 < best_d2:
            best_d2 = d2
            best_mile = cum[i] + t * (cum[i + 1] - cum[i])
            best_pt = (qy, qx / coslat)
    return best_mile, haversine(p, best_pt), best_pt


def bearing_deg(a, b):
    lat1, lat2 = math.radians(a[0]), math.radians(b[0])
    dlon = math.radians(b[1] - a[1])
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def cardinal_label(deg):
    if deg >= 315 or deg < 45:
        return "Northbound"
    if deg < 135:
        return "Eastbound"
    if deg < 225:
        return "Southbound"
    return "Westbound"
