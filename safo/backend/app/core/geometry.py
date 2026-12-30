from math import asin, cos, sin, radians, sqrt
from app.models.schemas import NoViario

def haversine(a: NoViario, b: NoViario) -> float:
    lat1,lat2 = radians(a.latitude),radians(b.latitude)
    dlat = lat2-lat1
    dlon = radians(b.longitude-a.longitude)
    h = sin(dlat/2)**2 + cos(lat1)*cos(lat2)*sin(dlon/2)**2
    return 2*6371008.8*asin(sqrt(min(1.,max(0.,h))))
