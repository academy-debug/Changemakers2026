def login_as(client, phone):
    resp = client.post("/login", data={"credential": phone}, follow_redirects=False)
    return resp


def test_cannot_see_other_team_contact(client, sample_data):
    login_as(client, "99112233")
    resp = client.get("/my-team")
    assert "77889900" not in resp.text
    assert "nar@test.com" not in resp.text


def test_can_see_own_team_contact(client, sample_data):
    login_as(client, "99112233")
    resp = client.get("/my-team")
    assert "99445566" in resp.text or "ganaa@test.com" in resp.text


def test_no_essay_in_response(client, sample_data):
    login_as(client, "99112233")
    resp = client.get("/my-team")
    text = resp.text.lower()
    assert "асуулт 2" not in text
    assert "асуулт 3" not in text
    assert "асуулт 5" not in text
    assert "мотиваци" not in text


def test_project_registration_leader_only(client, sample_data, db):
    from app.models import Team
    team = db.query(Team).filter_by(number=1).first()
    team.leader_id = sample_data["learner1"].id
    db.commit()

    login_as(client, "99445566")
    resp = client.post("/project", data={
        "project_name": "Тест төсөл",
        "project_description": "Тайлбар",
        "project_ai_solution": "AI шийдэл",
    }, follow_redirects=False)
    assert resp.status_code == 403


def test_rsvp_popup_shown_to_professional(client, sample_data):
    login_as(client, "99112233")
    resp = client.get("/my-team")
    assert resp.status_code == 200
    assert "rsvp-overlay" in resp.text
    assert "2026/12/26" in resp.text
    assert "2026/12/18" in resp.text


def test_rsvp_submission_is_immutable(client, sample_data, db):
    login_as(client, "99112233")

    first = client.post("/rsvp-graduation", data={"response": "yes"}, follow_redirects=False)
    assert first.status_code == 302

    second = client.post("/rsvp-graduation", data={"response": "no"}, follow_redirects=False)
    assert second.status_code == 409

    learner = db.query(type(sample_data["learner1"])).filter_by(code="YP001").first()
    assert learner.rsvp_graduation == "yes"
    assert learner.rsvp_graduation_at is not None


def test_rsvp_popup_shown_to_professional_without_team(client, sample_data, db):
    from app.models import Learner, TrackEnum

    learner = Learner(
        code="YP099",
        track=TrackEnum.professionals,
        surname="Тест",
        first_name="Баггүй",
        phone="99009900",
    )
    db.add(learner)
    db.commit()

    login_as(client, "99009900")
    resp = client.get("/my-team")
    assert resp.status_code == 200
    assert "rsvp-overlay" in resp.text
    assert "Баг олдсонгүй" in resp.text


def test_student_can_submit_graduation_rsvp(client, db):
    from app.models import Learner, TrackEnum

    learner = Learner(
        code="ST099",
        track=TrackEnum.students,
        surname="Оюутан",
        first_name="Тест",
        phone="99009901",
    )
    db.add(learner)
    db.commit()

    login_as(client, "99009901")
    page = client.get("/my-team")
    assert page.status_code == 200
    assert "rsvp-overlay" in page.text

    submit = client.post(
        "/rsvp-graduation",
        data={"response": "yes"},
        follow_redirects=False,
    )
    assert submit.status_code == 302
    assert learner.rsvp_graduation == "yes"


def test_admin_rsvp_summary_and_excel(client, sample_data, db):
    from io import BytesIO
    from openpyxl import load_workbook
    from app.models import Learner, TrackEnum

    sample_data["learner1"].rsvp_graduation = "yes"
    sample_data["learner2"].rsvp_graduation = "no"
    student = Learner(
        code="ST099",
        track=TrackEnum.students,
        surname="Оюутан",
        first_name="Тест",
        phone="99009901",
        rsvp_graduation="yes",
    )
    db.add(student)
    db.commit()

    client.post("/admin/login", data={"password": "testadmin"}, follow_redirects=False)
    dashboard = client.get("/admin")
    assert dashboard.status_code == 200
    assert "Оролцоно" in dashboard.text
    assert "Оролцохгүй" in dashboard.text
    assert "Хариулаагүй" in dashboard.text
    assert "Бат Болд" in dashboard.text
    assert "Оюутнууд" in dashboard.text
    assert "Оюутан Тест" in dashboard.text

    export = client.get("/admin/export/rsvp")
    assert export.status_code == 200
    assert export.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    workbook = load_workbook(BytesIO(export.content), read_only=True)
    rows = list(workbook.active.iter_rows(values_only=True))
    student_row = next(row for row in rows if row[1] == "ST099")
    assert student_row[0] == "Оюутнууд"
    assert student_row[7] == "Тийм"
