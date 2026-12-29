# 11.8B duplicate replay results

Seven focused journal tests passed, covering same-round replay, wrong session and base, changed payload, separation of later rounds, and inconsistent or unconfirmed replies. New D1–12 trial evidence is pending. Earlier 11.8A results remain historical controls.

Development socket checks D1–4 and D9–12 passed. D1–3 used two TCP frames with one logical member and one duplicate. D4 and D9–12 closed the second connection without an acknowledgement. These checks used generated arrays, a single local collector and a forwarded route tag. They do not establish restart or checkpoint behavior.
