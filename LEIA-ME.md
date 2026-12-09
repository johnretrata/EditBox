# EditBox

Ferramentas para editores de vídeo, com interface visual. Idealizado por **@johnretrata**.

| Aba | O que faz |
|---|---|
| **Baixar vídeo** | Baixa do YouTube, Instagram, TikTok e outros, em H.264/MP4 pronto para o Premiere. Fila com vários links, corte de trecho, 1080p/720p ou só o áudio em WAV. |
| **Converter vídeos** | Converte para H.264 com frame rate constante (CFR) e AAC 48 kHz. CPU, NVIDIA ou AMD. Se a placa de vídeo falhar, converte de novo pela CPU, sozinho. |
| **Extrair WAV** | Áudio em WAV 48 kHz / 16-bit, estéreo ou mono, escolhendo a faixa de áudio. |
| **Google Drive** | Baixa um arquivo ou escolhe o que baixar de uma pasta do Drive. Pede só permissão de leitura. |

Nas abas Converter e Extrair WAV, é só **arrastar vídeos ou pastas** para a janela.

## Como abrir

1. Dê dois cliques em **INICIAR.bat**.
   - Na primeira vez ele prepara tudo sozinho, em 2 a 4 minutos. Se o PC não tiver Python, ele baixa o instalador oficial do python.org e instala dentro de `python\`, sem mexer no resto do Windows.
   - Depois disso, abre direto.
2. Se uma aba avisar que falta yt-dlp, ffmpeg ou rclone, clique em **Baixar agora**. Nada é instalado no Windows: tudo vai para a pasta `ferramentas\`.
   O app também aproveita o `yt-dlp.exe` e o `ffmpeg.exe` que os `.bat` antigos já baixaram na pasta de cima, e o login do Google Drive feito pelo `Baixar_GDrive.bat`.

## Instalador e versão portátil

Rode **GERAR_VERSOES.bat** (depois de usar o INICIAR.bat uma vez). Ele cria, na pasta `versoes\`:

| Arquivo | Para quê |
|---|---|
| `EditBox-<versão>-Instalador.exe` | Instala como qualquer programa: escolhe "para todos" (Arquivos de Programas) ou "só para mim", cria atalho no Menu Iniciar e na Área de Trabalho, e aparece em "Adicionar ou remover programas" para desinstalar. |
| `EditBox-<versão>-Portatil.zip` | Descompacte em qualquer lugar (até num pendrive) e abra o `EditBox.exe`. Não instala nada: configurações, ferramentas e a pasta `EXPORT` ficam dentro da própria pasta. |

Na primeira vez, o GERAR_VERSOES.bat baixa o Inno Setup (programa gratuito que monta o instalador) do site oficial jrsoftware.org, instalado só para o seu usuário.

Onde o app guarda as coisas:
- **Instalado:** configurações e ferramentas em `%LOCALAPPDATA%\EditBox`, vídeos em `Vídeos\EditBox`.
- **Portátil** (o .zip, ou rodando pelo INICIAR.bat): tudo dentro da pasta do app. O que define isso é o arquivo `portatil.txt` ao lado do `EditBox.exe`.

Para lançar uma versão nova: mude `APP_VERSAO` em `editbox\__init__.py` e rode o GERAR_VERSOES.bat. O instalador novo atualiza o que já está instalado.

## O que mudou em relação aos .bat

- **Converter:** a troca automática da GPU para a CPU agora funciona (no .bat ela falhava). NVIDIA com `-b:v 0` para respeitar a qualidade pedida. `.webm`, `.avi` e `.mts` viram `.mp4` ao "manter a extensão" (o .bat tentava gravar H.264 em .webm e falhava). Não sobrescreve: se já existir, cria `nome (2).mp4`. Se você parar no meio, apaga o arquivo pela metade.
- **Baixar vídeo:** link de vídeo dentro de playlist baixa só o vídeo. Cortes do mesmo vídeo têm nomes diferentes. Só diz "Pronto" quando deu certo. Botão para atualizar o yt-dlp.
- **Extrair WAV:** escolhe a faixa de áudio (OBS e câmeras gravam mais de uma). Arquivos acima de 4 GB saem em RF64 em vez de corromper.
- **Google Drive:** rclone baixado direto do site oficial (sem winget). Pede só permissão de leitura (o .bat pedia leitura e escrita em todo o Drive). Mostra erro quando o download falha.

## Estrutura (para atualizações)

```
INICIAR.bat            abre o app (modo portátil, direto do código)
GERAR_VERSOES.bat      gera o instalador e o .zip portátil em versoes/
instalador/editbox.iss receita do instalador (Inno Setup)
main.py
config.json            criado sozinho: pastas e preferências
assets/editbox.ico     ícone do .exe
ferramentas/           yt-dlp, ffmpeg, ffprobe e rclone baixados pelo app
editbox/
  __init__.py          NOME, slogan, versão e idealizador (mude o nome do app aqui)
  app.py               janela, menu lateral e tela de abertura
  core/
    tema.py            cores e visual
    marca.py           ícone e tela de abertura (desenhados por código)
    config.py          configurações salvas
    ferramentas.py     acha e baixa yt-dlp / ffmpeg / rclone
    processo.py        roda os programas sem travar a tela
    ytdlp.py           comandos do yt-dlp
    ffmpeg.py          comandos do ffmpeg (converter, WAV) e leitura do progresso
    rclone.py          comandos do rclone (Google Drive)
  modulos/
    __init__.py        LISTA DAS ABAS (a ordem aqui é a ordem no menu)
    base.py            base comum de toda aba + aviso de ferramenta faltando
    fila.py            tabela de fila com progresso
    lote.py            base das abas de arrastar arquivos (Converter, WAV)
    baixar_video.py    converter.py    extrair_wav.py    google_drive.py
```

### Para criar uma aba nova

1. Crie `editbox/modulos/minha_aba.py` com uma classe que herda de `Modulo` (ou de `LoteFFmpeg`, se for processar arquivos com o ffmpeg: aí só faltam as opções e o comando).
2. Defina `NOME`, `ICONE`, `DESCRICAO` e monte a tela em `montar()`.
3. Coloque a classe na lista `MODULOS` em `editbox/modulos/__init__.py`.
4. Aumente `APP_VERSAO` em `editbox/__init__.py`.
