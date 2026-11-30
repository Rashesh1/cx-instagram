from cxig.guard import check_post, post_text
from tests.test_models import make

def problems(**over):
    return check_post(make(**over))

def test_clean_post_passes():
    assert problems() == []

def test_rate_rupee_symbol_blocked():
    assert problems(caption="Sirf ₹45 per sq ft")

def test_rate_per_tonne_blocked():
    assert problems(caption="Rate 1800 per tonne only")

def test_rs_number_blocked():
    assert problems(slides=[
        {"kind": "cover", "title": "Rs. 5000 mein"},
        {"kind": "steps", "title": "a", "steps": []}, {"kind": "cta", "title": "b"}])

def test_fixed_delivery_date_blocked():
    assert problems(caption="Maal 12 December ko deliver hoga")
    assert problems(caption="Your goods will arrive on 15th Jan")

def test_guarantee_blocked():
    assert problems(caption="100% safe, no damage guarantee")

def test_delivery_window_allowed():
    assert problems(caption="Delivery window 12-16 din ka hota hai") == []

def test_post_text_collects_everything():
    t = post_text(make())
    assert "Tiles ab train se bhi" in t and "Factory se pickup" in t and "Caption" in t

def test_indian_price_notation_blocked():
    assert problems(caption="Sirf 4500/- mein container")
    assert problems(caption="45 rupaye per box")
    assert problems(caption="Rate 2000 rupees")

def test_date_with_tak_blocked():
    assert problems(caption="Maal 15 dec tak pahunch jayega")
    assert problems(caption="15 December tak maal aapke paas")

def test_counts_and_windows_still_allowed():
    assert problems(caption="Har 3-4 din mein update, 10 container ek rake mein") == []


def test_guard_reads_new_slide_fields():
    from tests.test_models import make
    for slide in [
        {"kind": "cover", "photo": "rake-yard", "title": "x", "pills": ["Rs. 9000 only"]},
        {"kind": "steps", "title": "x", "steps": [{"t": "ok", "d": "100% safe"}]},
        {"kind": "cta", "title": "x", "chat": ["sabse sasta rate"]},
        {"kind": "photo", "photo": "rake-yard", "title": "x", "callouts": [{"t": "guarantee"}]},
    ]:
        p = make(slides=[slide, slide, slide])
        assert check_post(p), slide
