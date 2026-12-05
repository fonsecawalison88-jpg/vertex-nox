# VÉRTEX NÓX — Pacote Cinematográfico (`vnx-cinematico` v1.0.0)

Motor de edição reutilizável no estilo dos vídeos do canal (dossiê dark, Polaroids, painel de
investigação, legendas pop com palavra-chave amarela, palavra gigante com tremor, flash + whoosh,
trilha sombria com vento, -14 LUFS). 100% local: **FFmpeg + Python/Pillow**, sem serviços pagos,
sem credenciais, sem publicação.

## Estrutura

| Componente | Arquivo |
|---|---|
| Motor de edição e renderização (pipeline, cache/retomada, CLI) | `vnx_cine/motor.py`, `vnx_cine/__main__.py`, `vnx_cine/util.py` |
| Animações e movimentos de câmera (Ken Burns com easing, tremor, trajeto do painel, deriva em clipes do Flow, color grade) | `vnx_cine/camera.py` |
| Transições (xfade em grupos de 12, corte seco, fade-in/out) | `vnx_cine/transicoes.py` |
| Molduras Polaroid e painel de investigação (fita, sombra, alfinetes, fio vermelho, notas) | `vnx_cine/polaroid.py` |
| Títulos, legendas e destaques (ASS: legenda pop, gancho, etiqueta datilografada, gigante, flash, cartela “Arquivo Vértex”) | `vnx_cine/titulos.py` |
| Trilha sonora e efeitos sonoros (drone + vento procedural, whoosh, impacto, obturador, riser, ducking, loudnorm 2 passadas + limitador) | `vnx_cine/audio.py`, `assets/sons/` |
| Sincronização da narração (SRT/VTT por palavra; fallback silencedetect + proporção de letras) | `vnx_cine/sincronia.py` |
| Voz dos Shorts — referência **Lucas Calmo** | `vnx_cine/voz.py`, `config/voz.json` |
| Identidade visual (cores, fontes, tamanhos, tempos) | `config/estilo.json`, `assets/fontes/` (Anton, Bebas Neue, Special Elite — licenças OFL/Apache incluídas) |
| Dependências | `requirements.txt`, `scripts/instalar_termux.sh` |
| Localizar/copiar originais do Termux (somente leitura / só dentro do pacote) | `scripts/localizar_originais.sh`, `scripts/copiar_originais.sh` |
| Exemplo de Short (4 cenas: imagem, Polaroid, gigante+flash, painel) | `exemplo/projeto_short.json` |

## Uso

```bash
cd ~/youtube-automation-agent/vnx_cinematico
python -m vnx_cine importar --roteiro roteiro.txt --imagens img/ --formato short --saida projeto.json
python -m vnx_cine render projeto.json --previa     # 540p rápido para conferir
python -m vnx_cine render projeto.json              # final 1080x1920 / 1920x1080, preset medium crf 18
python -m vnx_cine render projeto.json --rapido     # Termux fraco: veryfast crf 21
python -m vnx_cine checar render/<id>/<id>_short.mp4  # ffprobe + LUFS + folha de contato
```

Rodar de novo retoma do ponto onde parou (clipes já renderizados não são refeitos).

### Projeto (`projeto.json`)

Tipos de cena: `imagem`, `video` (clipe do Flow), `polaroid`, `painel`, `titulo`.
Campos opcionais por cena: `camera` (`auto`, `zoom_in`, `zoom_out`, `pan_dir`, `pan_esq`, `push`,
`pull`, `subir`, `descer`, `tremor`, `fixo`), `transicao` (`fade`, `fadeblack`, `dissolve`, `corte`,
`wipeleft`, `slideup`…), `flash`, `gancho` (use `*palavra*` para amarelo), `etiqueta`, `gigante`,
`destaques`, `legenda_foto`, `fotos`/`notas`/`fios` (painel), `titulo`/`sub`/`duracao` (cartela), `sfx`.
No projeto: `formato` (`short`/`longo`), `narracao`, `legenda_narracao`, `trilha`, `atraso_voz`, `destaques`.

## Voz — Lucas Calmo (Shorts)

`config/voz.json → short.modo = "arquivo_obrigatorio"`. Os Shorts usam **exclusivamente** o MP3 da
voz Lucas Calmo fornecido manualmente (+ `.srt`/`.vtt` com o mesmo nome, se houver, para sincronia
exata). Sem o MP3, o render **para** — não há troca automática por Edge TTS. Nenhum serviço pago.

## Instalação + prévia no Termux (um comando)

```bash
curl -fsSLo ~/vnx-previa.sh https://raw.githubusercontent.com/fonsecawalison88-jpg/vertex-nox/claude/vertex-nox-production-package-pg934k/pacotes/vnx-cinematico/scripts/termux_previa.sh && bash ~/vnx-previa.sh ~/storage/shared/Download/lucas_calmo.mp3
```

## Proposta de integração ao agente (`~/youtube-automation-agent`) — NÃO aplicada

1. **Instalar lado a lado (sem tocar no agente):** copiar esta pasta para
   `~/youtube-automation-agent/vnx_cinematico/` e rodar `scripts/instalar_termux.sh` (⚠️ instala pacotes).
2. **Recuperar os originais:** `bash scripts/localizar_originais.sh > ~/vnx/originais.txt`
   (só leitura) → revisar → `scripts/copiar_originais.sh lista.txt` para `originais/`. Se o
   último vídeo usou parâmetros diferentes, ajustar só `config/estilo.json`.
3. **Teste isolado:** `python -m vnx_cine render exemplo/projeto_short.json --previa`.
4. **Adaptador (fase 2, com autorização + backup `vnx-backup.sh`):** na etapa E8 (Montagem) do
   agente, trocar a chamada atual do FFmpeg por:
   ```python
   subprocess.run([sys.executable, "-m", "vnx_cine", "importar", "--roteiro", roteiro,
                   "--imagens", pasta_img, "--formato", formato, "--saida", proj], cwd=VNX, check=True)
   subprocess.run([sys.executable, "-m", "vnx_cine", "render", proj, "--rapido"], cwd=VNX, check=True)
   ```
   mantendo o caminho antigo como *fallback* (flag `VNX_MOTOR=cinematico|legado` no config do agente).
5. **E9 (Pacote):** `python -m vnx_cine checar` entra no checklist; publicação continua manual.

## Limites conhecidos

- Os arquivos do último vídeo não estavam acessíveis nesta sessão (Termux não conectado); este pacote
  reconstrói a edição a partir das especificações registradas do canal. Use o passo 2 para comparar.
- Sem legenda da narração, a sincronia é aproximada (pausas + letras).
