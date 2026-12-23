FORBIDDEN_FIELDS = {"rating", "ratings", "reviews", "review_count", "fee", "consultation_fee", "distance",
                    "doctor_count", "beds", "bed_availability", "emergency_capacity", "wait_time"}


def search(client, **params):
    r = client.get("/api/v1/hospitals", params={"page_size": 100, **params})
    assert r.status_code == 200, r.text
    return r.json()


def test_search_all_returns_imported_directory(client):
    body = search(client)
    assert body["total"] == 74
    names = [h["name"] for h in body["items"]]
    assert names == sorted(names, key=str.lower)  # deterministic name order, no quality ranking
    for h in body["items"]:
        assert not FORBIDDEN_FIELDS & set(h)


def test_search_by_name(client):
    body = search(client, q="park hospital")
    assert [h["name"] for h in body["items"]] == ["Park Hospital, Patiala"]


def test_search_by_address_text(client):
    body = search(client, q="Bhupindra Road")
    names = {h["name"] for h in body["items"]}
    assert "Manipal Hospitals, Patiala" in names


def test_search_by_specialty(client):
    body = search(client, specialty="ophthalmology")
    assert body["total"] == 10
    assert all(any(s["slug"] == "ophthalmology" for s in h["specialties"]) for h in body["items"])


def test_search_by_category(client):
    assert search(client, category="Government")["total"] == 6
    assert search(client, category="Unknown")["total"] == 1
    assert search(client, category="Private")["total"] == 67
    assert client.get("/api/v1/hospitals", params={"category": "Excellent"}).status_code == 422


def test_search_by_pincode_and_locality(client):
    samana = search(client, pincode="147101")
    assert [h["name"] for h in samana["items"]] == ["Dr. Johris Multispeciality Hospital, Samana"]
    rajpura = {h["name"] for h in search(client, locality="Rajpura")["items"]}
    assert {"Neelam Hospital", "Dashmesh Hospital", "Dinesh Children Hospital"} <= rajpura
    assert "Park Hospital, Patiala" not in rajpura


def test_search_no_results(client):
    body = search(client, q="zzzz-no-such-hospital")
    assert body == {"items": [], "total": 0, "page": 1, "page_size": 100}


def test_search_like_wildcards_are_escaped(client):
    assert search(client, q="%")["total"] == 0


def test_pagination(client):
    first = client.get("/api/v1/hospitals", params={"page": 1, "page_size": 10}).json()
    second = client.get("/api/v1/hospitals", params={"page": 2, "page_size": 10}).json()
    assert first["total"] == 74 and len(first["items"]) == 10
    assert not {h["id"] for h in first["items"]} & {h["id"] for h in second["items"]}


def test_match_tiers_are_transparent(client):
    r = client.get("/api/v1/hospitals/match", params={"specialty": "neurology"})
    items = r.json()
    tiers = [h["match_tier"] for h in items]
    assert tiers[0] == "EXACT"
    order = ["EXACT", "RELATED", "MULTISPECIALITY_FALLBACK"]
    assert tiers == sorted(tiers, key=order.index)
    exact = [h for h in items if h["match_tier"] == "EXACT"]
    related = [h for h in items if h["match_tier"] == "RELATED"]
    assert all(any(s["slug"] == "neurology" for s in h["specialties"]) for h in exact)
    # Vardaan lists neurosurgery (configured as related) but not neurology.
    assert "Vardaan Multispeciality & Trauma Centre" in {h["name"] for h in related}
    for tier in order:
        names = [h["name"] for h in items if h["match_tier"] == tier]
        assert names == sorted(names, key=str.lower)


def test_hospital_detail_source_link_only_when_present(client, db):
    from tests.conftest import hospital_by_name

    park = hospital_by_name(db, "Park Hospital, Patiala")
    singla = hospital_by_name(db, "Singla Hospital")
    arihant = hospital_by_name(db, "Arihant Hospital")
    d1 = client.get(f"/api/v1/hospitals/{park.id}").json()
    assert d1["verification_source_url"] == "https://www.parkhospital.in/patiala/park-hospital-patiala"
    assert d1["specialty_raw"].startswith("Cardiology")
    assert d1["doctors"] == []  # no fabricated doctors
    assert {d["slug"] for d in d1["departments"]} >= {"cardiology", "orthopaedics"}
    assert client.get(f"/api/v1/hospitals/{singla.id}").json()["verification_source_url"] is None
    d3 = client.get(f"/api/v1/hospitals/{arihant.id}").json()
    assert d3["verification_source_url"] is None  # "Arihant hospital" is not a URL


def test_hospital_detail_data_notes(client, db):
    from tests.conftest import hospital_by_name

    arora = hospital_by_name(db, "Arora hospital")
    notes = client.get(f"/api/v1/hospitals/{arora.id}").json()["data_notes"]
    assert any(n["code"] == "MISSING_ADDRESS" for n in notes)


def test_suspicious_telephone_numbers_carry_a_note(client):
    items = search(client)["items"]
    flagged = {h["name"] for h in items if h["telephone_note"]}
    # Exactly the numbers the importer flagged (probable lost leading 0 / unusual length).
    assert flagged == {
        "Anmol hospital", "Gian Sagar Medical College & Hospital", "Longia Eye Hospital",
        "Mehar Multispecialty Hospital", "CHC Model Town", "Gupta Hospital (S.C.G. Memorial)",
    }
    park = next(h for h in items if h["name"] == "Park Hospital, Patiala")
    assert park["telephone_note"] is None and park["telephone"] == "07448000000"  # value itself never altered


def test_hospital_detail_404(client):
    r = client.get("/api/v1/hospitals/999999")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_facets(client):
    body = client.get("/api/v1/hospitals/facets").json()
    assert body["categories"] == {"Government": 6, "Private": 67, "Unknown": 1}
    assert {f["value"] for f in body["localities"]} == {"Patiala", "Rajpura", "Samana", "Nabha"}


def test_specialties_endpoint(client):
    specs = client.get("/api/v1/specialties").json()
    by_slug = {s["slug"]: s for s in specs}
    assert len(specs) == 30
    assert by_slug["dentistry"]["hospital_count"] == 14
    assert by_slug["emergency-trauma"]["is_bookable"] is False
    bookable = client.get("/api/v1/specialties", params={"bookable_only": True}).json()
    assert "emergency-trauma" not in {s["slug"] for s in bookable}
