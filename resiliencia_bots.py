import time

def executar_com_retry(fn, tentativas=2, espera_base_seg=3.0, deve_retentar=None):
    ultimo_erro = None
    for idx in range(tentativas):
        try:
            return fn()
        except Exception as exc:
            ultimo_erro = exc
            if deve_retentar and not deve_retentar(exc):
                raise
            if idx == tentativas - 1:
                raise
            time.sleep(espera_base_seg * (idx + 1))
    raise ultimo_erro

class CooldownPerfis:
    def __init__(self, ttl_segundos=3600.0):
        self.ttl = ttl_segundos
        self._bloqueados = {}
    def bloqueado(self, chave):
        exp = self._bloqueados.get(chave)
        if exp is None:
            return False
        if time.monotonic() >= exp:
            del self._bloqueados[chave]
            return False
        return True
    def registrar_falha(self, chave):
        self._bloqueados[chave] = time.monotonic() + self.ttl
