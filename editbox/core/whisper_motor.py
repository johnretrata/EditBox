"""Motor de transcrição do EditBox (faster-whisper).

Este arquivo NÃO é importado pelo app: ele roda no Python separado do motor (pasta motor_whisper),
que tem o faster-whisper instalado. O app chama:

    python whisper_motor.py ARQUIVO --saida PASTA --nome BASE --modelo turbo --idioma auto ...

e lê as linhas que começam com "EBX " (JSON). As outras linhas são só registro.

Melhorias em relação ao TRANSCREVER.BAT:
  - GPU com plano B de verdade: se a placa falhar ao carregar OU no meio da transcrição
    (ex.: falta uma DLL do cuDNN), recomeça na CPU. Se o processo inteiro cair, o app chama de novo com --dispositivo cpu.
  - Caminhos chegam como argumentos separados (espaço, acento e aspas no nome não quebram nada).
  - Idioma escolhido ou detectado.
  - Gera também legenda SRT para o Premiere.
"""

import argparse
import glob
import json
import os
import sys
import time


def emitir(tipo, **dados):
    print("EBX " + json.dumps({"t": tipo, **dados}, ensure_ascii=False), flush=True)


def preparar_dlls_nvidia():
    """As bibliotecas CUDA instaladas pelo pip (nvidia-cublas/cudnn) ficam em site-packages/nvidia/*/bin."""
    for pasta in sys.path:
        if not pasta.endswith("site-packages"):
            continue
        for dll_dir in glob.glob(os.path.join(pasta, "nvidia", "*", "bin")) + glob.glob(os.path.join(pasta, "nvidia", "*", "lib")):
            os.environ["PATH"] = dll_dir + os.pathsep + os.environ.get("PATH", "")
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(dll_dir)
                except OSError:
                    pass


def tem_cuda() -> bool:
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


class ErroModelo(Exception):
    def __init__(self, modelo, detalhe):
        super().__init__(f"Não foi possível baixar o modelo “{modelo}”. Verifique a internet e tente de novo. ({detalhe})")
        self.modelo, self.detalhe = modelo, detalhe


def obter_modelo(nome, pasta_modelos):
    """Usa o modelo já baixado; se não tiver, baixa (só na primeira vez)."""
    from faster_whisper.utils import download_model
    try:
        return download_model(nome, local_files_only=True, cache_dir=pasta_modelos)
    except Exception:
        emitir("fase", v="Baixando o modelo (só na primeira vez)…")
        try:
            return download_model(nome, cache_dir=pasta_modelos)
        except Exception as e:
            raise ErroModelo(nome, f"{type(e).__name__}: {e}") from e


def transcrever(caminho_modelo, dispositivo, args):
    from faster_whisper import WhisperModel
    if dispositivo == "cuda":
        modelo = WhisperModel(caminho_modelo, device="cuda", compute_type="float16")
        emitir("motor", v="GPU NVIDIA")
    else:
        threads = min(os.cpu_count() or 4, 8)
        modelo = WhisperModel(caminho_modelo, device="cpu", compute_type="int8", cpu_threads=threads)
        emitir("motor", v="CPU")

    emitir("fase", v="Analisando o áudio…")
    idioma = None if args.idioma == "auto" else args.idioma
    segmentos, info = modelo.transcribe(args.midia, language=idioma, vad_filter=True, word_timestamps=True)
    emitir("info", duracao=info.duration or 0, idioma=info.language,
           prob=round(getattr(info, "language_probability", 0) or 0, 2))
    lista = []
    t0 = time.time()
    for s in segmentos:
        palavras = [(w.start, w.end, w.word) for w in (s.words or [])]
        lista.append((s.start, s.end, s.text.strip(), palavras))
        emitir("prog", pos=round(s.end, 2), vel=round(s.end / max(0.1, time.time() - t0), 1))
    return lista


# ------------------------------------------------------------------ saídas
def ts(seg, sep="."):
    ms_total = int(round(max(0.0, seg) * 1000))
    h, resto = divmod(ms_total, 3_600_000)
    m, resto = divmod(resto, 60_000)
    s, ms = divmod(resto, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _palavras(lista):
    for _, _, _, palavras in lista:
        for ini, fim, texto in palavras:
            if texto.strip():
                yield ini, fim, texto


def _juntar(palavras):
    # o Whisper já devolve " palavra" com o espaço na frente (funciona também para japonês/chinês, sem espaço)
    return "".join(p[2] for p in palavras).strip()


def blocos_legenda(lista, max_chars=84, max_seg=6.0, pausa=0.8):
    """Quebra a fala em legendas curtas (até 2 linhas de ~42 letras, até 6 s), como o Premiere espera."""
    blocos, atual = [], []
    for w in _palavras(lista):
        if atual:
            texto = _juntar(atual)
            quebra = (w[0] - atual[-1][1] > pausa
                      or len(texto) + len(w[2]) > max_chars
                      or w[1] - atual[0][0] > max_seg
                      or (texto[-1:] in ".?!" and len(texto) >= 20))
            if quebra:
                blocos.append(atual)
                atual = []
        atual.append(w)
    if atual:
        blocos.append(atual)
    if not blocos:  # sem tempos por palavra: usa as frases
        return [(s, e, t) for s, e, t, _ in lista if t]
    return [(b[0][0], b[-1][1], _juntar(b)) for b in blocos]


def duas_linhas(texto, limite=42):
    if len(texto) <= limite or " " not in texto:
        return texto
    meio = len(texto) // 2
    espacos = [i for i, c in enumerate(texto) if c == " "]
    corte = min(espacos, key=lambda i: abs(i - meio))
    return texto[:corte].strip() + "\n" + texto[corte:].strip()


def escrever_srt(caminho, lista):
    blocos = blocos_legenda(lista)
    with open(caminho, "w", encoding="utf-8-sig", newline="\r\n") as f:
        for n, (ini, fim, texto) in enumerate(blocos, 1):
            if n < len(blocos):
                fim = min(fim, blocos[n][0])  # sem sobreposição
            fim = max(fim, ini + 0.3)
            f.write(f"{n}\n{ts(ini, ',')} --> {ts(fim, ',')}\n{duas_linhas(texto)}\n\n")


def escrever_txt(caminho, lista):
    with open(caminho, "w", encoding="utf-8") as f:
        for ini, fim, texto, _ in lista:
            if texto:
                f.write(f"[{ts(ini)} --> {ts(fim)}] {texto}\n")


def escrever_palavras(caminho, lista):
    with open(caminho, "w", encoding="utf-8") as f:
        for ini, fim, texto in _palavras(lista):
            f.write(f"[{ts(ini)} --> {ts(fim)}] {texto.strip()}\n")


def escrever_llc(caminho, lista, nome_midia):
    """Projeto do LosslessCut: um segmento por trecho de fala (mesma regra do .bat)."""
    cortes, atual = [], []
    for w in _palavras(lista):
        if atual and (w[0] - atual[-1][1] > 1.2 or w[1] - atual[0][0] >= 30.0):
            cortes.append(atual)
            atual = []
        atual.append(w)
    if atual:
        cortes.append(atual)
    dados = {
        "version": 1,
        "mediaFileName": nome_midia,
        "cutSegments": [{"start": round(c[0][0], 3), "end": round(c[-1][1], 3), "name": _juntar(c)[:60]} for c in cortes],
    }
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


SAIDAS = {
    "srt": ("{}.srt", escrever_srt),
    "txt": ("{}_TRANSCRICAO.txt", escrever_txt),
    "palavras": ("{}_PALAVRAS.txt", escrever_palavras),
    "llc": ("{}.llc", None),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("midia")
    ap.add_argument("--saida", required=True)
    ap.add_argument("--nome", required=True)
    ap.add_argument("--modelo", default="turbo")
    ap.add_argument("--idioma", default="auto")
    ap.add_argument("--formatos", default="srt,txt,palavras,llc")
    ap.add_argument("--dispositivo", default="auto", choices=["auto", "cpu"])
    ap.add_argument("--modelos", required=True, help="pasta onde ficam os modelos baixados")
    args = ap.parse_args()

    preparar_dlls_nvidia()
    emitir("fase", v="Carregando o modelo…")
    caminho_modelo = obter_modelo(args.modelo, args.modelos)

    lista = None
    if args.dispositivo == "auto" and tem_cuda():
        try:
            lista = transcrever(caminho_modelo, "cuda", args)
        except Exception as e:  # falta DLL, pouca memória de vídeo, driver antigo…
            emitir("aviso", v=f"A placa de vídeo falhou ({type(e).__name__}: {e}). Recomeçando na CPU…")
    if lista is None:
        lista = transcrever(caminho_modelo, "cpu", args)

    os.makedirs(args.saida, exist_ok=True)
    gerados = []
    for fmt in [f for f in args.formatos.split(",") if f in SAIDAS]:
        modelo_nome, funcao = SAIDAS[fmt]
        caminho = os.path.join(args.saida, modelo_nome.format(args.nome))
        if fmt == "llc":
            escrever_llc(caminho, lista, os.path.basename(args.midia))
        else:
            funcao(caminho, lista)
        gerados.append(caminho)
    emitir("fim", arquivos=gerados, falas=len(lista))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except ErroModelo as e:  # o app traduz pelo código
        emitir("erro", v=str(e), codigo="modelo", modelo=e.modelo, detalhe=e.detalhe)
        sys.exit(1)
    except Exception as e:
        emitir("erro", v=f"{type(e).__name__}: {e}")
        sys.exit(1)
