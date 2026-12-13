from test_bookings import BookingApi, booking_api  # noqa: F401


def test_analytics_requires_admin_and_counts_reservations(booking_api: BookingApi):  # noqa: F811
    api = booking_api
    path = "/api/cinema/analytics"
    assert api.client.get(path, headers=api.headers[0]).status_code == 403
    empty = api.client.get(path, headers=api.headers[2])
    assert empty.status_code == 200
    assert empty.json()["totals"]["confirmed"] == 0
    assert empty.json()["activity"] == []
    first = api.client.post(api.path + "/book", headers=api.headers[0], json={"tickets": 2})
    assert first.status_code == 201
    second = api.client.post(api.path + "/book", headers=api.headers[0], json={"tickets": 1})
    assert second.status_code == 201
    assert api.cancel(second.json()["id"]).is_success
    report = api.client.get(path, headers=api.headers[2]).json()
    assert report["totals"] == {
        "confirmed": 1,
        "tickets": 2,
        "cancelled": 1,
        "value": first.json()["total_price"],
    }
    assert len(report["recent"]) == 2
    assert report["activity"][0]["tickets"] == 2
