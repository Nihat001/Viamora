from tests.conftest import auth_headers, login_user, make_trip, make_user, register_user


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_register_login_and_current_user(client):
    created = register_user(client)
    token = login_user(client)

    me = client.get("/users/me", headers=auth_headers(token))
    rejected = client.get("/users/me")

    assert created["email"] == "traveler@example.com"
    assert me.status_code == 200
    assert me.json()["email"] == "traveler@example.com"
    assert rejected.status_code == 401


def test_authenticated_user_can_get_and_update_preferences(client):
    token = make_user(client, "prefs@example.com")

    initial = client.get("/preferences/me", headers=auth_headers(token))
    update = client.put(
        "/preferences/me",
        headers=auth_headers(token),
        json={
            "budget_min": "150.00",
            "budget_max": "900.00",
            "interests": "museums, cafes, walking",
            "travel_style": "cultural",
            "pace": "balanced",
            "transport_preference": "public transport",
            "food_preference": "local",
            "indoor_outdoor_preference": "mixed",
        },
    )
    retrieved = client.get("/preferences/me", headers=auth_headers(token))

    assert initial.status_code == 200
    assert update.status_code == 200
    assert retrieved.status_code == 200
    assert retrieved.json()["budget_min"] == "150.00"
    assert retrieved.json()["budget_max"] == "900.00"
    assert retrieved.json()["travel_style"] == "cultural"
    assert retrieved.json()["pace"] == "balanced"


def test_create_trip_generates_days_and_can_be_retrieved(client):
    token = make_user(client, "trip-owner@example.com")

    created = make_trip(client, token)
    retrieved = client.get(f"/trips/{created['id']}", headers=auth_headers(token))

    assert created["title"] == "Budapest spring break"
    assert len(created["trip_days"]) == 3
    assert [day["day_number"] for day in created["trip_days"]] == [1, 2, 3]
    assert retrieved.status_code == 200
    assert retrieved.json()["id"] == created["id"]


def test_create_update_reorder_and_delete_itinerary_items(client):
    token = make_user(client, "planner@example.com")
    trip = make_trip(client, token)
    day_id = trip["trip_days"][0]["id"]

    first = client.post(
        f"/trips/{trip['id']}/days/{day_id}/items",
        headers=auth_headers(token),
        json={
            "title": "Castle walk",
            "place_name": "Buda Castle",
            "start_time": "10:00:00",
            "end_time": "11:30:00",
            "estimated_cost": "20.00",
            "item_type": "sightseeing",
        },
    )
    second = client.post(
        f"/trips/{trip['id']}/days/{day_id}/items",
        headers=auth_headers(token),
        json={
            "title": "Lunch",
            "place_name": "Central Market Hall",
            "start_time": "12:00:00",
            "end_time": "13:00:00",
            "estimated_cost": "25.00",
            "item_type": "food",
        },
    )

    first_item = first.json()
    second_item = second.json()
    updated = client.put(
        f"/itinerary-items/{first_item['id']}",
        headers=auth_headers(token),
        json={"title": "Castle district walk", "estimated_cost": "22.50"},
    )
    reordered = client.put(
        f"/trips/{trip['id']}/days/{day_id}/reorder",
        headers=auth_headers(token),
        json={"item_ids": [second_item["id"], first_item["id"]]},
    )
    deleted = client.delete(f"/itinerary-items/{first_item['id']}", headers=auth_headers(token))
    missing = client.get(f"/itinerary-items/{first_item['id']}", headers=auth_headers(token))

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert updated.status_code == 200
    assert updated.json()["title"] == "Castle district walk"
    assert updated.json()["estimated_cost"] == "22.50"
    assert reordered.status_code == 200
    assert [item["id"] for item in reordered.json()["itinerary_items"]] == [second_item["id"], first_item["id"]]
    assert deleted.status_code == 204
    assert missing.status_code == 404


def test_second_user_cannot_access_or_modify_first_users_trip_or_item(client):
    owner_token = make_user(client, "owner@example.com")
    intruder_token = make_user(client, "intruder@example.com")
    trip = make_trip(client, owner_token)
    day_id = trip["trip_days"][0]["id"]
    item = client.post(
        f"/trips/{trip['id']}/days/{day_id}/items",
        headers=auth_headers(owner_token),
        json={"title": "Museum visit", "place_name": "Museum", "item_type": "museum"},
    ).json()

    trip_read = client.get(f"/trips/{trip['id']}", headers=auth_headers(intruder_token))
    trip_update = client.put(
        f"/trips/{trip['id']}",
        headers=auth_headers(intruder_token),
        json={"title": "Stolen itinerary"},
    )
    item_read = client.get(f"/itinerary-items/{item['id']}", headers=auth_headers(intruder_token))
    item_update = client.put(
        f"/itinerary-items/{item['id']}",
        headers=auth_headers(intruder_token),
        json={"title": "Changed by intruder"},
    )

    assert trip_read.status_code == 404
    assert trip_update.status_code == 404
    assert item_read.status_code == 404
    assert item_update.status_code == 404


def test_admin_endpoint_rejects_normal_user_and_allows_admin(client):
    normal_token = make_user(client, "normal@example.com")
    admin_token = make_user(client, "admin@example.com", admin=True)

    normal_response = client.get("/admin/overview", headers=auth_headers(normal_token))
    admin_response = client.get("/admin/overview", headers=auth_headers(admin_token))

    assert normal_response.status_code == 403
    assert admin_response.status_code == 200
    assert "user_count" in admin_response.json()
