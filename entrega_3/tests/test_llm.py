from ombu import llm


class RespuestaFalsa:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return b"{}"


def test_post_json_identifica_el_cliente_con_user_agent(monkeypatch):
    recibidos = {}

    def urlopen(request, **_kwargs):
        recibidos["user_agent"] = request.get_header("User-agent")
        return RespuestaFalsa()

    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)

    llm._post_json("https://api.example.test", {}, {})

    assert recibidos["user_agent"] == "DAI-Grupo2/1.0"


# ── Reintentos ante 429 / 503 ───────────────────────────────────────────────

def _http(code, retry_after=None):
    import email.message
    import urllib.error
    headers = email.message.Message()
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return urllib.error.HTTPError("https://x", code, "error", headers, None)


def test_respeta_el_retry_after_del_proveedor():
    from ombu.llm import _espera
    assert _espera(_http(429, 30), 1) == 30
    assert _espera(_http(429), 1) == 5 and _espera(_http(503), 3) == 20
    assert _espera(_http(429, 3600), 1) == 90                 # nunca espera más de ESPERA_MAXIMA


def test_reintenta_el_429_y_despues_responde(monkeypatch):
    from ombu import llm
    respuestas = [_http(429, 1), _http(429, 1), "ok"]

    def falso(*args, **kwargs):
        r = respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(llm, "llamar_modelo", falso)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    assert llm.llamar_con_reintentos("s", "u", "groq", "k") == "ok"
