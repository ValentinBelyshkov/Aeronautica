## Latitude and longitude to metres and back on a flat earth around a reference point.
## The scale is the one ArduPilot uses, so positions agree with the simulated GPS.
class_name Geo
extends RefCounted

const DEGREE_M := 111318.84502145034       # LATLON_TO_M of ArduPilot


## Length of one degree of longitude between two latitudes.
static func _lon_scale(lat_a: float, lat_b: float) -> float:
	return DEGREE_M * cos(deg_to_rad(0.5 * (lat_a + lat_b)))


## Metres [east, north] from the reference point to a place.
static func offset(ref_lat: float, ref_lon: float, lat: float, lon: float) -> Array:
	return [(lon - ref_lon) * _lon_scale(ref_lat, lat), (lat - ref_lat) * DEGREE_M]


## [latitude, longitude] of the point that many metres east and north of the reference.
static func place(ref_lat: float, ref_lon: float, east: float, north: float) -> Array:
	var lat := ref_lat + north / DEGREE_M
	return [lat, ref_lon + east / _lon_scale(ref_lat, lat)]
