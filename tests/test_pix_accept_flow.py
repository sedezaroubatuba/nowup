import binascii
import pytest
from nowup_pix_accept import payment_details
from test_checkout247 import checkout

def order(status="confirmed", method="pix"):
    return dict(status=status, payment_method=method, pix_key="test@example.com", total_cents=12345,
                order_code="NU-000123", display_name="Loja Teste", merchant_city="Ubatuba")

@pytest.mark.parametrize("status", ["new","reviewing","awaiting_approval","revision_approved","whatsapp","rejected","cancelled","completed"])
def test_no_pix_before_accept_or_after_close(status):
    assert payment_details(order(status)) is None

def test_pix_only_for_accepted_pix_order():
    assert payment_details(order(method="cash")) is None
    details = payment_details(order())
    payload = details["payload"]
    assert "5406123.45" in payload and "test@example.com" in payload
    assert payload[-4:] == f"{binascii.crc_hqx(payload[:-4].encode(), 0xffff):04X}"
    assert details["image"].startswith("data:image/png;base64,")

@pytest.mark.parametrize("mode", ["panel","hybrid","whatsapp"])
def test_tracking_payment_gate_and_whatsapp_button(checkout, mode):
    m,client,url,data,_,customer=checkout
    with m.db() as c:
        c.execute("UPDATE professionals SET order_receive_mode=?,whatsapp='12999999999',pix_key='test@example.com' WHERE slug=?", (mode,url.split("/")[2]))
    response=client.post(url,data=data,follow_redirects=False)
    assert response.status_code==303
    path=response.headers["location"]
    page=client.get(path)
    assert page.status_code==200
    assert "test@example.com" not in page.text and "nu-pix-payload" not in page.text
    if mode=="whatsapp":
        assert "nu-whatsapp-order" in page.text and "location.assign(a.href)" not in page.text
    else:
        with m.db() as c:
            c.execute("UPDATE orders SET status='confirmed' WHERE tracking_token=?", (path.split("/")[-1],))
        page=client.get(path)
        assert page.status_code==200 and "nu-pix-payload" in page.text
