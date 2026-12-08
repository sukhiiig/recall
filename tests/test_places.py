from places import PlacesRequest, demo_places, recommend_places


def request(city='San Francisco', diet='', history=None):
    d = demo_places()
    return PlacesRequest(city=city, diet=diet, history=d['history'] if history is None else history, candidates=d['candidates'])


def test_positive_and_negative_ratings():
    rows = recommend_places(request())
    assert rows[0]['place']['id'] == 'c1'
    assert rows[0]['evidence'][0]['name'] == 'Saffron Table'
    assert rows[-1]['score'] < 0
    assert rows[-1]['negative_evidence']


def test_city_and_diet():
    rows = recommend_places(request('Berkeley', 'vegan'))
    assert [r['place']['id'] for r in rows] == ['c7']


def test_cold_start():
    rows = recommend_places(request(history=[]))
    assert all(r['score'] == 0 and not r['evidence'] for r in rows)


def test_visited_exclusion():
    d = demo_places()
    d['history'].append({**d['candidates'][0], 'rating': 8.5})
    rows = recommend_places(request(history=d['history']))
    assert 'c1' not in [r['place']['id'] for r in rows]


def test_places_api(tmp_path, monkeypatch):
    import database
    from fastapi.testclient import TestClient
    from app import app
    monkeypatch.setattr(database, 'db_path', tmp_path / 'places.db')
    with TestClient(app) as client:
        assert client.get('/places').status_code == 200
        d = client.get('/api/places/demo').json()
        assert d['fictional'] is True
        result = client.post('/api/places/recommend', json={**d, 'city': 'Berkeley', 'diet': 'vegan'})
        assert result.status_code == 200
        assert result.json()[0]['place']['id'] == 'c7'
        assert client.post('/api/places/recommend', json={**d, 'city': 'Berkeley', 'diet': 'bad'}).status_code == 422


def test_nearby_groups_and_distance():
    from places import NearbyRequest, nearby_places, distance_miles
    d = demo_places()
    result = nearby_places(NearbyRequest(lat=37.775, lng=-122.417, radius_miles=2, **d))
    assert 'c1' in [row['place']['id'] for row in result['saved']]
    assert 'h2' in [row['place']['id'] for row in result['favorites']]
    assert 'c2' in [row['place']['id'] for row in result['matches']]
    assert all(row['distance_miles'] <= 2 for group in result.values() for row in group)
    assert distance_miles(0, 0, 0, 0) == 0


def test_nearby_api_and_unconfigured_geocoding(tmp_path, monkeypatch):
    import database
    from app import app
    from fastapi.testclient import TestClient
    monkeypatch.setattr(database, 'db_path', tmp_path / 'places.db')
    monkeypatch.delenv('GEOAPIFY_API_KEY', raising=False)
    with TestClient(app) as client:
        d = client.get('/api/places/demo').json()
        response = client.post('/api/places/nearby', json={**d, 'lat':37.775,'lng':-122.417,'radius_miles':2,'diet':'vegan'})
        assert response.status_code == 200
        assert [r['place']['id'] for r in response.json()['matches']] == ['c2']
        assert client.post('/api/places/geocode', json={'address':'San Francisco'}).status_code == 503
        assert client.post('/api/places/nearby', json={**d, 'lat':100,'lng':0}).status_code == 422
