"""Download com identificação, nova tentativa e tempo limite. Sem bibliotecas externas."""
import gzip, time, urllib.error, urllib.request

# O INMET recusa clientes sem identificação. Este texto diz quem está consultando.
AGENTE = "RadarGranizo/2.0 (+https://github.com/rjaco/radar-granizo)"


def baixar(url, tentativas=3, limite=90, binario=False):
    erro = None
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=limite) as r:
                corpo = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    corpo = gzip.decompress(corpo)
                return corpo if binario else corpo.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            erro = e
            if e.code in (401, 403, 404, 410):   # recusa ou endereço morto: insistir não ajuda
                break
        except Exception as e:
            erro = e
        if n < tentativas - 1:
            time.sleep(3 * (n + 1))
    raise RuntimeError(f"{url.split('?')[0]}: {erro}")
