<h1 align="center">
  <br>
  <img src="assets/logo-128.png" alt="YouTube Music Light" width="80">
  <br>
  YouTube Music Light
  <br>
</h1>

<p align="center">
  Cliente desktop nativo e leve do YouTube Music para Windows: interface Qt (sem navegador embutido), fila e rádio como no original, letra sincronizada por palavra, tela cheia com fundo desfocado, biblioteca com login, podcasts, controles de mídia do Windows e bandeja.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/PySide6-6.12-41CD52?style=for-the-badge&logo=qt&logoColor=white" />
  <img src="https://img.shields.io/badge/FFmpeg-Qt_Multimedia-007808?style=for-the-badge&logo=ffmpeg&logoColor=white" />
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=for-the-badge&logo=windows&logoColor=white" />
</p>

> Projeto não oficial, sem relação com o Google/YouTube. Pode violar os Termos de Serviço do YouTube; use por sua conta e risco.

---

## Telas

### Início
Prateleiras de playlists e mixes recomendados (com a sua conta, as recomendações são as suas). Passar o mouse num card mostra tocar, rádio e o menu ⋮; as páginas mais usadas são pré-carregadas enquanto o mouse está em cima.

![Início](docs/screenshots/inicio.png)

---

### Explorar e Humores
Lançamentos, paradas, clipes e episódios, além de "Humores e gêneros" (clima, festa, foco, rock, sertanejo…).

![Explorar](docs/screenshots/explorar.png)

![Humores e gêneros](docs/screenshots/humores.png)

---

### Busca
Sugestões enquanto digita, buscas recentes e filtros por músicas, vídeos, álbuns, artistas, playlists, podcasts e episódios.

![Busca](docs/screenshots/busca.png)

![Buscas recentes](docs/screenshots/busca-recentes.png)

---

### Artista
Capa grande, ouvintes e inscritos, aleatório e rádio do artista, top músicas, álbuns, singles, vídeos, playlists e "fãs também gostam". Páginas de canal (podcasts e criadores) também abrem aqui.

![Artista](docs/screenshots/artista.png)

---

### Álbum
Capa, ano, duração e lista de faixas com tocar, aleatório, rádio e salvar na biblioteca.

![Álbum](docs/screenshots/album.png)

---

### Fila, Letra e Relacionados
Painel lateral com **A seguir** (arrastar para reordenar), **Letra** e **Relacionados**. A letra é sincronizada **por palavra** quando existe, com ajuste fino de ±0,5 s.

![Letra sincronizada](docs/screenshots/letra.png)

![Fila](docs/screenshots/fila.png)

---

### Tela cheia
Capa, fundo desfocado com as cores da música, controles e letra em grande. `Esc` sai.

![Tela cheia](docs/screenshots/tela-cheia.png)

---

### Menu de contexto
Botão direito (ou ⋮) em qualquer item. O menu muda conforme o tipo — faixa, álbum, playlist, artista ou podcast — e tem ícones, capa e ações como tocar em seguida, rádio, salvar na biblioteca e copiar link.

![Menu de contexto](docs/screenshots/menu-contexto.png)

---

### Salvar na playlist
Com login, o submenu lista suas playlists **com a capa e a quantidade de itens**, mais "Nova playlist".

![Salvar na playlist](docs/screenshots/salvar-na-playlist.png)

---

### Criar e editar playlists
Janela própria, sem a barra do sistema: contadores de caracteres e privacidade em três opções (Particular, Não listada, Pública). Excluir pede confirmação.

![Editar playlist](docs/screenshots/editar-playlist.png)

---

## Funcionalidades

### Navegação
- **Início** e **Explorar**: lançamentos, em alta, paradas do Brasil, humores e gêneros, episódios e clipes
- **Busca** com sugestões, histórico e filtros
- Páginas de **artista, álbum, playlist e podcast**, com voltar/avançar (`Alt+←` / `Alt+→`) que **devolve a rolagem** de onde você estava
- **Cache de páginas** com validade por tipo de conteúdo: voltar a uma tela já vista é instantâneo e é invalidado quando você altera a biblioteca (curtir, salvar, editar playlist)
- **Pré-carregamento ao passar o mouse**: 300 ms sobre um card já busca a página dele
- Todo link de artista/podcast leva à página certa (auditado em 165 destinos)

### Player
- Tocar/pausar, anterior (volta ao início se passou de 3 s), próxima, busca na barra, volume, mudo, aleatório e repetir (desligado, todas, uma)
- **Fila**: arrastar para reordenar, remover, tocar em seguida, adicionar e limpar; **salvar a fila como playlist**
- **Rádio**: tocar qualquer faixa monta a fila "a seguir"; rádio e aleatório de artista, álbum e playlist
- **Autoplay** quando a fila acaba; as 2 próximas faixas são pré-carregadas (troca em ~0,15 s)
- **Minimizar para a bandeja** continua tocando; **instância única**
- **Temporizador de sono** e **velocidade** de 0,5x a 2x (episódios, mantém o tom da voz)
- **Qualidade do áudio**: Alta (~130 kbps opus), Normal (~70) ou Baixa (~50)
- Estado salvo (fila, posição, volume, modos e janela), restaurado sem tocar sozinho

### Letra
- Letra **sincronizada por palavra** (lrcmux), com LRCLIB como reserva, alinhada aos tempos de linha do YouTube
- Clicar na linha pula para ela; letra estática quando não há sincronia
- Linha atual também na barra do player; ajuste de ±0,5 s

### Tela cheia
- Capa, informações da faixa, controles e letra em grande
- Fundo desfocado com as cores da capa e espectro de áudio
- Animações de entrada/saída e ícones desenhados no próprio app (sem arquivos de imagem)

### Integração com o Windows
- **Teclas de mídia** e overlay com capa e barra de progresso (SMTC)
- **Bandeja** com Tocar, Próxima, Anterior, Mostrar e Sair
- **Fixar na barra de tarefas** mantém o ícone e reabre o app (AUMID + propriedades do atalho)
- **Iniciar com o Windows** (só na bandeja)

### Com login
- **Biblioteca**: Playlists, Músicas, Curtidas, Álbuns, Artistas, Inscrições, Podcasts, Episódios salvos, Histórico e Uploads
- **Curtir** e **não gostei** (pula a faixa), no player e no menu
- **Playlists**: criar, editar (título, descrição, privacidade), excluir e remover faixas
- **Salvar na biblioteca** álbum/playlist/podcast e **inscrever-se** em artistas
- **Histórico** registrado após 30 s ou metade da faixa
- **Podcasts**: salvar episódio para mais tarde e **retomada automática** de onde parou ("Retomando de mm:ss")

---

## Conta (login)

1. Botão **Entrar** no canto superior direito abre a janela de entrada: **Entrar com o Google** (ou **Continuar sem conta**). Durante o login, a janela mostra os passos (abrir o navegador → entrar no Google → concluir), o tempo restante, **Cancelar** e **Tentar de novo**. Com a sessão expirada, ela vira **Continuar como <seu nome>**.
2. Abre o navegador padrão se for da família Chromium (Brave, Chrome, Edge, Vivaldi, Opera); senão, o Edge.
3. Usa um **perfil temporário isolado** (você digita o login uma vez). A sessão é lida pelo protocolo DevTools e o perfil é apagado ao terminar; o navegador morre junto se o app fechar.
4. Só os **cookies do YouTube** são guardados, **cifrados com DPAPI**, em `%APPDATA%\ytmusic-leve\auth.bin`.
5. Alternativa: **Entrar colando cabeçalhos** (instruções na própria janela).

O login embutido (QtWebEngine) não é usado porque o Google bloqueia ("Este navegador ou app pode não ser seguro"). Sair: **Conta ▾ → Sair da conta**. Limitação: entra sempre na conta principal (`authuser 0`).

---

## Instalação

### Opção 1: executável (sem instalar Python)

1. Baixe `YouTube-Music-Light-win64.zip` (ou gere com `build_exe.ps1`, abaixo) e extraia.
2. Abra `YouTube Music Light.exe`.
3. É preciso ter o **Node.js** no PATH (o yt-dlp usa para os desafios JS do YouTube).

### Opção 2: pelo código

Requisitos: Windows 10/11, Python 3.12+ e Node.js no PATH.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ytmusicapi yt-dlp yt-dlp-ejs PySide6-Essentials PySide6-Addons winrt-runtime winrt-Windows.Media winrt-Windows.Media.Playback winrt-Windows.Storage.Streams winrt-Windows.Foundation psutil
.\.venv\Scripts\pythonw.exe -m ytmusic_leve
```

Use `--hidden` para iniciar só na bandeja.

### Gerar o executável

```powershell
.\build_exe.ps1
```

Gera `dist\YouTube Music Light\YouTube Music Light.exe` (pasta com tudo dentro, ~155 MB) e `dist\YouTube-Music-Light-win64.zip` (~70 MB) com PyInstaller.

---

## Usar em mais de um computador (trabalho e casa)

O código fica no GitHub; cada computador tem uma cópia. O fluxo é sempre o mesmo:

1. **Antes de sair de um lugar**, salve e envie: `git add -A`, `git commit -m "..."`, `git push`.
2. **Ao chegar no outro**, puxe as novidades: dê duplo clique em **`Atualizar.bat`**, ou abra **Configurações → Sobre → Atualizações** no app e clique em **Verificar** e depois **Atualizar e reiniciar**.

A atualização nunca perde trabalho:
- se há alterações locais ainda não salvas no git, ela **para** e lista os arquivos (`Atualizar.bat --guardar` guarda e devolve depois);
- se os dois computadores mudaram o mesmo trecho de histórico (divergência), ela **para** e explica;
- se `requirements.txt` mudou, instala as dependências novas sozinha.

Na primeira vez em um computador novo: `git clone https://github.com/HickysDev/ytb-music-light.git`, crie o `.venv` e rode `pip install -r requirements.txt` (a instalação está em **Instalação → Opção 2**). O login é por computador (os cookies ficam em `%APPDATA%`).

## Atalhos

| Atalho | Ação |
|---|---|
| Espaço | Tocar/pausar |
| Ctrl+→ / Ctrl+← | Próxima / anterior |
| Ctrl+↑ / Ctrl+↓ | Volume |
| Ctrl+M | Mudo |
| Ctrl+F | Busca |
| Alt+← / Alt+→ | Voltar / avançar |
| Ctrl+L | Letra |
| F5 | Recarregar página |
| Esc | Sair da tela cheia / fechar diálogo |
| Ctrl+Q | Sair |

---

## Stack

- **Python 3.14** e **PySide6 6.12** (Qt Widgets + QtMultimedia com backend FFmpeg)
- **ytmusicapi** (catálogo), com extensões próprias para páginas de canal, episódios e prateleiras extras
- **yt-dlp + yt-dlp-ejs** (URL do áudio)
- **winrt** (controles de mídia do Windows)
- **lrcmux.dev** e **LRCLIB** (letras sincronizadas)
- **pytest + pytest-qt** (testes)

## Estrutura

```
ytmusic_leve/
├── api.py            catálogo (ytmusicapi), cache e contadores de mudança
├── player.py         reprodução (QtMultimedia), fila e pré-carregamento
├── stream.py         resolução da URL do áudio (yt-dlp)
├── lyrics.py         letra sincronizada (lrcmux/LRCLIB)
├── auth.py, login.py cookies cifrados (DPAPI) e login pelo navegador
├── smtc.py, taskbar.py, startup.py   integração com o Windows
└── ui/
    ├── main_window.py   janela, navegação, menus e ações
    ├── pages.py         Início, Explorar, Busca, Artista, Álbum, Playlist, Biblioteca…
    ├── now_playing.py   tela cheia, letra e espectro
    ├── menus.py         menus de contexto (StyledMenu)
    ├── dialogs.py       diálogos de playlist e confirmação
    └── page_cache.py    cache de páginas e estatísticas de navegação
```

## Dados do usuário

Ficam em `%APPDATA%\ytmusic-leve`:

- `settings.ini`: configurações e estado salvo
- `auth.bin`: cookies do YouTube cifrados com DPAPI
- `app.log`: log com rotação de 1 MB
- `img-cache`: cache de imagens (limite de 200 MB)
- caches do yt-dlp

## Testes

```powershell
pip install pytest pytest-qt pytest-timeout
python -m pytest tests/unit tests/ui                          # offline, usa fixtures
python -m pytest -m live tests/live                           # usa a rede, volume 0
python -m pytest -m live_auth tests/live/test_live_auth.py    # usa o login salvo
python tests/smoke_app.py shots                               # abre o app real, tira prints e mede a RAM
```

Contagem atual: **434 testes offline** passando. O teste com conta cria e exclui uma playlist particular temporária ("ytmusic-leve-teste") e restaura o estado de qualquer avaliação que fizer; não mexe em histórico, inscrições ou playlists existentes.

## Limitações conhecidas

- Abrir uma faixa que não foi pré-carregada leva de 5 a 8 s (tempo do yt-dlp para resolver o áudio).
- Se o YouTube mudar algo e o áudio parar: `pip install -U yt-dlp yt-dlp-ejs` (no executável, gere de novo com `build_exe.ps1`).
- Memória: ~210 MB tocando e ~130 MB ocioso.
- Fora do escopo: downloads offline, Chromecast, Samples, comentários, "Ouvir junto" e envio de uploads.
- Conta de marca ou secundária não é suportada.
- A busca filtrada por álbuns e playlists usa o idioma inglês internamente (bug do ytmusicapi com "pt"); os nomes continuam os originais.

## Checklist manual

Itens que não dá para testar automaticamente:

- [ ] Tecla de mídia Play/Pause pausa e retoma.
- [ ] O overlay do Windows mostra título, artista e capa e responde a próxima/anterior.
- [ ] Fechar a janela mantém o áudio; clicar na bandeja reabre.
- [ ] Abrir uma 2ª vez só traz a 1ª para frente.
- [ ] Sair fecha em menos de 2 s.
- [ ] Reabrir restaura a fila e a posição.
