from math import radians, sin, cos, asin, sqrt
from typing import Literal
from pydantic import BaseModel, Field


class Place(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    cuisine: str = Field(min_length=1, max_length=100)
    tags: list[str] = Field(default_factory=list, max_length=30)
    diets: list[str] = Field(default_factory=list, max_length=10)
    rating: float | None = Field(default=None, ge=0, le=10)
    favorite: str = Field(default='', max_length=300)
    source: str = Field(default='Manual entry', max_length=200)
    saved: bool = False


class PlacesRequest(BaseModel):
    city: str = Field(min_length=1, max_length=100)
    history: list[Place] = Field(max_length=500)
    candidates: list[Place] = Field(max_length=500)
    diet: Literal['', 'vegetarian', 'vegan', 'no-beef'] = ''


def features(place):
    return {x.strip().casefold() for x in [place.cuisine, *place.tags] if x.strip()}


def recommend_places(request, filter_city=True):
    """Rank unseen candidates by rating-weighted taste overlap. Return evidence."""
    seen = {p.id for p in request.history}
    rated = [p for p in request.history if p.rating is not None]
    # A neutral rating of 5 contributes no preference; disliked places penalize matches.
    denominator = sum(abs(p.rating - 5) for p in rated)
    results = []
    for candidate in request.candidates:
        if candidate.id in seen or (filter_city and candidate.city.casefold() != request.city.casefold()):
            continue
        if request.diet and request.diet not in {d.casefold() for d in candidate.diets}:
            continue
        positive, negative, total = [], [], 0.0
        for prior in rated:
            shared = features(candidate) & features(prior)
            if not shared:
                continue
            similarity = len(shared) / len(features(candidate) | features(prior))
            contribution = (prior.rating - 5) * similarity
            total += contribution
            evidence = {'name': prior.name, 'rating': prior.rating, 'favorite': prior.favorite,
                        'source': prior.source, 'shared': sorted(shared), 'weight': contribution}
            if contribution > 0:
                positive.append(evidence)
            elif contribution < 0:
                negative.append(evidence)
        results.append({'place': candidate.model_dump(),
                        'score': round(total / denominator, 4) if denominator else 0.0,
                        'evidence': sorted(positive, key=lambda x: -x['weight'])[:3],
                        'negative_evidence': sorted(negative, key=lambda x: x['weight'])[:3]})
    return sorted(results, key=lambda r: (-r['score'], r['place']['name'].casefold()))


class NearbyRequest(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_miles: float = Field(default=2, gt=0, le=50)
    history: list[Place] = Field(max_length=500)
    candidates: list[Place] = Field(max_length=500)
    diet: Literal['', 'vegetarian', 'vegan', 'no-beef'] = ''


def distance_miles(lat1, lng1, lat2, lng2):
    # Haversine distance measures the straight-line distance on the globe.
    lat1, lng1, lat2, lng2 = map(radians, [lat1, lng1, lat2, lng2])
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * 3958.76 * asin(sqrt(min(1, max(0, a))))


def nearby_places(request):
    def distance(place):
        return distance_miles(request.lat, request.lng, place.lat, place.lng)

    def is_nearby(place):
        matches_diet = not request.diet or request.diet in {d.casefold() for d in place.diets}
        return matches_diet and distance(place) <= request.radius_miles

    favorites = []
    for place in request.history:
        if place.rating is not None and place.rating >= 8 and is_nearby(place):
            favorites.append({'place': place.model_dump(), 'distance_miles': round(distance(place), 2)})
    favorites.sort(key=lambda row: (-row['place']['rating'], row['distance_miles'], row['place']['name']))

    # Use all past ratings for taste, even if those visits were in other cities.
    candidates = [place for place in request.candidates if is_nearby(place)]
    ranking = PlacesRequest(city='Nearby', history=request.history, candidates=candidates, diet=request.diet)
    ranked = recommend_places(ranking, filter_city=False)
    by_id = {place.id: place for place in candidates}
    for row in ranked:
        row['distance_miles'] = round(distance(by_id[row['place']['id']]), 2)
    ranked.sort(key=lambda row: (-row['score'], row['distance_miles'], row['place']['name']))
    return {
        'favorites': favorites,
        'saved': [row for row in ranked if row['place']['saved']],
        'matches': [row for row in ranked if not row['place']['saved'] and row['score'] > 0],
    }


def demo_places():
    # Fictional places and ratings, with illustrative coordinates only.
    def p(id, name, city, lat, lng, cuisine, tags, diets, rating=None, favorite='', saved=False):
        return dict(id=id, name=name, city=city, lat=lat, lng=lng, cuisine=cuisine,
                    tags=tags.split(','), diets=diets.split(',') if diets else [],
                    rating=rating, favorite=favorite, saved=saved, source='Fictional demo')
    sf, bk = 'San Francisco', 'Berkeley'
    return {'fictional': True, 'history': [
        p('h1','Saffron Table',bk,37.871,-122.269,'Indian','spicy,paneer,creamy','vegetarian,no-beef',9.5,'Paneer tikka'),
        p('h2','Little Basil',sf,37.764,-122.421,'Thai','spicy,noodles,herbs','vegetarian,no-beef',9.0,'Chili basil noodles'),
        p('h3','Dough & Leaf',sf,37.781,-122.432,'Italian','pizza,cheese,creamy','vegetarian,no-beef',8.4,'Mushroom pizza'),
        p('h4','Sweet Corner',bk,37.867,-122.259,'Bakery','sweet,pastry','vegetarian,no-beef',3.5,'')],
        'candidates': [
        p('c1','Cardamom House',sf,37.775,-122.417,'Indian','spicy,paneer,creamy','vegetarian,no-beef',favorite='Chili paneer',saved=True),
        p('c2','Lemongrass Lane',sf,37.789,-122.407,'Thai','spicy,noodles,herbs','vegan,vegetarian,no-beef',favorite='Basil noodles'),
        p('c3','Fig & Flour',sf,37.797,-122.423,'Italian','pizza,cheese,creamy','vegetarian,no-beef',favorite='White pizza'),
        p('c4','Sugar Window',sf,37.759,-122.435,'Bakery','sweet,pastry','vegetarian,no-beef',favorite='Cream pastry'),
        p('c5','Market Grill',sf,37.784,-122.449,'American','grilled,savory','',favorite='Grilled special'),
        p('c6','Cumin Kitchen',bk,37.879,-122.268,'Indian','spicy,paneer,creamy','vegetarian,no-beef',favorite='Paneer wrap'),
        p('c7','Ginger Bowl',bk,37.863,-122.267,'Thai','spicy,noodles,herbs','vegan,vegetarian,no-beef',favorite='Spicy noodles',saved=True),
        p('c8','Olive Oven',bk,37.875,-122.252,'Italian','pizza,cheese','vegetarian,no-beef',favorite='Margherita') ]}
