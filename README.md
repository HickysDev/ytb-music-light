# YouTube Music Light

Cliente desktop nativo do YouTube Music para Windows 11, sem navegador embutido (sem WebView). A interface é Qt Widgets e o áudio sai pelo backend FFmpeg do Qt Multimedia.

> Projeto não oficial. Pode violar os Termos de Serviço do YouTube.

## Status

- **Fase 1: pronta** (sem login).
- **Fase 2: pronta** (login, biblioteca, curtir, playlists próprias, inscrições, histórico, salvar fila como playlist).
- **Fase 3: pronta**, exceto envio de uploads, que saiu do escopo a pedido do usuário. Listar e tocar uploads existe; enviar não.

## Stack

- Python 3.14 e PySide6 6.12 (Qt Widgets + QtMultimedia com FFmpeg)
- ytmusicapi 1.12 (catálogo)
- yt-dlp + yt-dlp-ejs (URL do áudio; usa o Node.js instalado para os desafios JS do YouTube)
- winrt (controles de mídia do Windows)

## Funcionalidades (Fase 1)

- **Início** e **Explorar**: novos lançamentos, em alta, humores e gêneros, paradas do Brasil, episódios e clipes.
- **Busca** com sugestões e filtros: tudo, músicas, vídeos, álbuns, artistas, playlists, podcasts e episódios.
- **Páginas** de artista, álbum, playlist e podcast, com voltar e avançar.
- **Player**: tocar/pausar; anterior (volta ao início se passou de 3 s); próxima; seek; volume; mudo; aleatório; repetir (desligado, todas, uma).
- **Fila**: arrastar para reordenar, remover, tocar em seguida, adicionar e limpar.
- **Rádio**: a partir de qualquer faixa, tocar uma música monta a fila "a seguir", como no YouTube Music. Também há rádio e aleatório de artista e de playlist.
- **Autoplay** quando a fila acaba.
- **Letra** sincronizada (destaca a linha atual; clicar na linha pula para ela) ou estática.
- **Aba Relacionados.**
- **Menu de contexto** (botão direito): ir para artista e álbum, copiar link.
- **Controles de mídia do Windows**: teclas de mídia e overlay com capa e barra de progresso.
- **Bandeja**: fechar a janela continua tocando. O menu tem Tocar, Próxima, Anterior, Mostrar e Sair.
- **Instância única**: abrir de novo só traz a janela já aberta para frente.
- **Estado salvo** (fila, posição, volume, modos e janela), restaurado sem tocar sozinho.

## Conta (login)

- Botão **Entrar** no canto inferior esquerdo → **Entrar com a conta Google (abre seu navegador)**.
- Abre o navegador padrão se ele for da família Chromium (Brave, Chrome, Edge, Vivaldi, Opera). Senão, usa o Edge.
- Usa um perfil temporário isolado, então é preciso digitar o login uma vez. A sessão é lida pelo protocolo DevTools e o perfil é apagado ao terminar.
- O navegador fica vinculado ao processo de login (Job Object) e morre junto se o app fechar.
- Só os cookies do YouTube são usados. Ficam cifrados com DPAPI em `%APPDATA%\ytmusic-leve\auth.bin`.
- Alternativa: **Entrar colando cabeçalhos** (instruções na própria janela).
- O login embutido (QtWebEngine) não é usado, porque o Google bloqueia ("Este navegador ou app pode não ser seguro").
- **Sair**: botão **Conta ▾** → **Sair da conta**.
- Sessão expirada mostra aviso para entrar de novo. Sem internet, mostra **Conta (sem conexão)** e não desloga.
- Limitação: entra sempre na conta principal (`authuser 0`). Conta de marca ou secundária não é suportada.

## Funcionalidades com login

- **Biblioteca**, com abas: Playlists, Músicas, Curtidas, Álbuns, Artistas, Inscrições, Podcasts, Episódios salvos, Histórico e Uploads.
- **Curtir** e **não gostei** na barra do player e no menu. Não gostei pula a faixa.
- **Adicionar a playlist**: submenu com suas playlists e "+ Nova playlist".
- **Playlists**: criar, editar (título, descrição, privacidade) e excluir. Remover faixa de playlist própria.
- **Salvar fila como playlist.**
- **Salvar álbum ou playlist** na biblioteca.
- **Inscrever-se** em artista.
- **Histórico**: a reprodução é registrada após 30 s ou metade da faixa. Dá para remover itens do histórico.
- **Salvar episódio** para mais tarde.

## Podcasts e qualidade (Fase 3)

- **Qualidade do áudio** em Configurações (barra lateral): Alta (~130 kbps, opus), Normal (~70 kbps) ou Baixa (~50 kbps). Vale a partir da próxima música.
- **Velocidade** de 0,5x a 2x na barra do player. O botão só aparece em episódios e mantém o tom da voz.
- **Retomada automática** de onde parou em cada episódio. Avisa "Retomando de mm:ss". Não retoma se estiver nos primeiros 30 s ou a menos de 60 s do fim.

## Requisitos

- Windows 10 ou 11
- Python 3.12+
- Node.js no PATH

## Instalação

No PowerShell, dentro da pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ytmusicapi yt-dlp yt-dlp-ejs PySide6-Essentials PySide6-Addons winrt-runtime winrt-Windows.Media winrt-Windows.Media.Playback winrt-Windows.Storage.Streams winrt-Windows.Foundation psutil
```

Para executar:

```powershell
.\.venv\Scripts\pythonw.exe -m ytmusic_leve
```

Use `--hidden` para iniciar só na bandeja.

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
| Ctrl+Q | Sair |

## Dados do usuário

Ficam em `%APPDATA%\ytmusic-leve`:

- `settings.ini`: configurações e estado salvo.
- `auth.bin`: cookies do YouTube cifrados com DPAPI (login).
- `app.log`: log com rotação de 1 MB.
- `img-cache`: cache de imagens, com limite de 200 MB.
- Caches do yt-dlp.

## Testes

Instalar as dependências de teste:

```powershell
pip install pytest pytest-qt pytest-timeout
```

Rodar:

```powershell
python -m pytest tests/unit tests/ui    # offline, usa fixtures em tests/fixtures
python -m pytest -m live tests/live     # usa a rede, volume 0
python -m pytest -m live_auth tests/live/test_live_auth.py   # usa o login salvo
python tests/smoke_app.py shots         # abre o app real, tira prints e mede a RAM
```

Para regravar as fixtures com respostas reais: `python tests/record_fixtures.py`.

Contagem atual: 122 testes offline e 21 ao vivo (16 gerais e 5 com conta).

O teste com conta cria e exclui uma playlist particular temporária "ytmusic-leve-teste". Também avalia uma faixa, um álbum e um episódio que estavam sem avaliação e depois restaura o estado original. Não mexe em histórico, inscrições ou playlists existentes.

## Limitações conhecidas

- Abrir uma faixa que não foi pré-carregada leva de 5 a 8 s, que é o tempo do yt-dlp para resolver o áudio. As 2 próximas faixas da fila são pré-carregadas e trocam em cerca de 0,15 s.
- Quando o YouTube muda algo e o áudio para de funcionar: `pip install -U yt-dlp yt-dlp-ejs`.
- Memória: ~208 MB privados tocando (meta era 200 MB) e ~127 MB ocioso.
- Fora do escopo: modo vídeo, downloads offline, Chromecast, Samples, comentários, "Ouvir junto" e envio de uploads.
- A busca filtrada por álbuns e playlists usa o idioma inglês internamente por causa de um bug do ytmusicapi com "pt". Os nomes continuam os originais.

## Checklist manual

Itens que não dá para testar automaticamente:

- [ ] Tecla de mídia Play/Pause pausa e retoma.
- [ ] Overlay do Windows mostra título, artista e capa, responde a próxima/anterior e a barra de progresso avança.
- [ ] Fechar a janela mantém o áudio; clicar na bandeja reabre.
- [ ] Abrir uma 2ª vez só traz a 1ª para frente.
- [ ] Sair fecha em menos de 2 s.
- [ ] Reabrir restaura a fila e a posição.
