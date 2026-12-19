# EditBox

Ferramentas para editores de vídeo, com interface visual. Idealizado por **@johnretrata**.

| Aba | O que faz |
|---|---|
| **Baixar vídeo** | Baixa do YouTube, Instagram, TikTok e outros, em H.264/MP4 pronto para o Premiere. Fila com vários links, corte de trecho, 1080p/720p ou só o áudio em WAV. |
| **Converter vídeos** | Converte para H.264 com frame rate constante (CFR) e AAC 48 kHz. CPU, NVIDIA ou AMD. Se a placa de vídeo falhar, converte de novo pela CPU, sozinho. |
| **Extrair WAV** | Áudio em WAV 48 kHz / 16-bit, estéreo ou mono, escolhendo a faixa de áudio. |
| **Google Drive** | Baixa um arquivo ou escolhe o que baixar de uma pasta do Drive. Pede só permissão de leitura. |
| **Transcrever** | Transforma a fala de vídeos e áudios em texto com o Whisper (faster-whisper): legenda **SRT para o Premiere**, texto com tempos, palavra por palavra e projeto do **LosslessCut** (.llc). Aceita links também. Usa a placa NVIDIA se tiver e volta para a CPU sozinho se ela falhar. O motor é instalado com um clique só por quem for usar. |
| **Sobre** | Créditos, ☕ apoio ao projeto (Pix e Ko-fi) e uma caixa para mandar sugestões por email ou pelo GitHub. |

Nas abas Converter, Extrair WAV e Transcrever, é só **arrastar vídeos ou pastas** para a janela.

## Como abrir

1. Dê dois cliques em **INICIAR.bat**.
   - Na primeira vez ele prepara tudo sozinho, em 2 a 4 minutos. Se o PC não tiver Python, ele baixa o instalador oficial do python.org e instala dentro de `python\`, sem mexer no resto do Windows.
   - Depois disso, abre direto.
2. Se uma aba avisar que falta yt-dlp, ffmpeg ou rclone, clique em **Baixar agora**.
   Nada é instalado no Windows: tudo vai para a pasta `ferramentas\`.
   O app também aproveita o `yt-dlp.exe` e o `ffmpeg.exe` que os `.bat` antigos já baixaram na pasta de cima, e o login do Google Drive feito pelo `Baixar_GDrive.bat`.
3. Na aba Transcrever, o botão **Instalar motor** baixa um Python próprio com o faster-whisper para `motor_whisper\` (uns 350 MB; com placa NVIDIA, mais ~1,3 GB das bibliotecas CUDA). Os modelos vão para `motor_whisper\modelos` na primeira vez que forem usados. Apagar a pasta `motor_whisper` desinstala tudo.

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

Para lançar uma versão nova: mude `APP_VERSAO` em `editbox\__init__.py`, rode o GERAR_VERSOES.bat e crie uma Release no GitHub com a tag `vX.Y.Z` e os dois arquivos de `versoes\`. O instalador novo atualiza o que já está instalado.

**Buscar atualizações:** o app consulta a última Release do GitHub (no máximo 1 vez por dia, ao abrir; dá para desligar na aba Sobre, que também tem o botão "Buscar atualizações"). Na versão instalada, "Baixar e instalar" baixa o `-Instalador.exe` da Release e roda. Na portátil, abre a página da Release. Por isso os nomes dos arquivos têm que continuar `...-Instalador.exe` e `...-Portatil.zip`.

## Aviso do Windows SmartScreen

Ao rodar o instalador, o Windows pode mostrar **"O Windows protegeu o computador"**. Isso acontece porque o app é novo e ainda não tem assinatura digital paga; não significa que há algo errado. Clique em **Mais informações** e depois em **Executar assim mesmo**.

Se o navegador bloquear o download, abra o menu do download e escolha **Manter**.

## O que mudou em relação aos .bat

- **Converter:** a troca automática da GPU para a CPU agora funciona (no .bat ela falhava). NVIDIA com `-b:v 0` para respeitar a qualidade pedida. `.webm`, `.avi` e `.mts` viram `.mp4` ao "manter a extensão" (o .bat tentava gravar H.264 em .webm e falhava). Não sobrescreve: se já existir, cria `nome (2).mp4`. Se você parar no meio, apaga o arquivo pela metade.
- **Baixar vídeo:** link de vídeo dentro de playlist baixa só o vídeo. Cortes do mesmo vídeo têm nomes diferentes. Só diz "Pronto" quando deu certo. Botão para atualizar o yt-dlp.
- **Extrair WAV:** escolhe a faixa de áudio (OBS e câmeras gravam mais de uma). Arquivos acima de 4 GB saem em RF64 em vez de corromper.
- **Transcrever** (TRANSCREVER.BAT): nomes com espaço, acento ou aspas não quebram mais. Se a placa falhar no meio da transcrição (ex.: falta uma DLL do cuDNN), recomeça na CPU em vez de cair. Nome do vídeo do YouTube vem do próprio yt-dlp, então não "some". Download de link sem recodificar (bem mais rápido). Escolha de idioma (ou detectar) e legenda SRT.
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
motor_whisper/         motor de transcrição e modelos (criado pela aba Transcrever)
editbox/
  __init__.py          NOME, slogan, versão, idealizador e LINKS DE APOIO (Pix, Ko-fi, email)
  app.py               janela, menu lateral e tela de abertura
  core/
    tema.py            cores e visual
    marca.py           ícone e tela de abertura (desenhados por código)
    config.py          configurações salvas
    atualizacao.py     busca versão nova nas Releases do GitHub
    idioma.py          idioma da interface (tr("texto"))
    traducoes.py       textos em inglês e espanhol
    ferramentas.py     acha e baixa yt-dlp / ffmpeg / rclone
    processo.py        roda os programas sem travar a tela
    ytdlp.py           comandos do yt-dlp
    ffmpeg.py          comandos do ffmpeg (converter, WAV) e leitura do progresso
    rclone.py          comandos do rclone (Google Drive)
    whisper.py         instala o motor de transcrição e monta o comando
    whisper_motor.py   o motor em si (roda no Python do motor, não no do app)
  modulos/
    __init__.py        LISTA DAS ABAS (a ordem aqui é a ordem no menu)
    base.py            base comum de toda aba + aviso de ferramenta faltando
    fila.py            tabela de fila com progresso
    lote.py            base das abas de arrastar arquivos (Converter, WAV)
    baixar_video.py    converter.py    extrair_wav.py    google_drive.py
    transcrever.py     sobre.py     atualizar.py (janela de versão nova)
```

## Apoio e sugestões

Os links ficam em `editbox/__init__.py`: `LINK_PIX`, `LINK_KOFI` e `EMAIL_SUGESTOES`. Link vazio esconde o botão; sem nenhum link, o "☕ Apoie" some do app. O botão Sponsor do GitHub fica em `.github/FUNDING.yml`.

## Idiomas

O app fala português, inglês e espanhol (seletor 🌐 no canto de baixo do menu; troca e reinicia o app). Na primeira vez, ele segue o idioma do Windows. No código, todo texto da tela fica dentro de `tr("...")`, em português. As versões em inglês e espanhol ficam em `editbox/core/traducoes.py`, uma linha por texto.

### Para criar uma aba nova

1. Crie `editbox/modulos/minha_aba.py` com uma classe que herda de `Modulo` (ou de `LoteFFmpeg`, se for processar arquivos com o ffmpeg: aí só faltam as opções e o comando).
2. Defina `NOME`, `ICONE`, `DESCRICAO` e monte a tela em `montar()`.
3. Coloque a classe na lista `MODULOS` em `editbox/modulos/__init__.py`.
4. Envolva os textos da tela em `tr("...")` e coloque as traduções em `editbox/core/traducoes.py`.
5. Aumente `APP_VERSAO` em `editbox/__init__.py`.
