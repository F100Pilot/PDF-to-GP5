# TODO

Ideias por fazer. Cada item diz em que projeto se faz: **PDF-to-GP5** (esta aplicação) ou **RockForge**.

## Conversão PDF → GP5 (PDF-to-GP5)

- [x] **Nomes dos acordes** (PDF-to-GP5 + RockForge). Os símbolos por cima da tab ("Am", "G/B"…) vão para o GP5, nos PDFs de editores, com o diagrama do que se toca (falta nas tabs em texto e nas imagens). Os PDFs que tenho aqui (Songsterr) não têm nenhum, portanto faltam PDFs para testar. Do lado do RockForge também há trabalho: hoje descarta os nomes do GP e grava o `chordName` do Rocksmith vazio (`domain/chords.py`); os nomes que mostra são calculados a partir das notas.
- [x] **Quintinas e septinas (5 e 7).** Lidas como as tercinas e as sextinas, com o número entre parênteses rectos (5 e 7 no tempo de 4). Outras quiálteras (9, 10…) continuam com ritmo estimado.
- [ ] **Técnicas em falta:** tremolo picking (traços na haste), trilo (tr~~), alavanca (dip/dive) e volume swell. O RockForge já trata o tremolo e o trilo. Preciso de PDFs que as tenham.
- [x] **rit. / accel.** como mudanças graduais de andamento: nos PDFs de editores, uma mudança por tempo até ao andamento escrito a seguir (ou 75 % / 133 %); "a tempo" volta atrás. Falta nas tabs em texto e nas imagens.
- [x] **Ler tabs a partir de um print — fase 2: tab gravada em imagem** (PNG/JPEG/WebP, ou PDF só com imagens). `app/extract/raster_tab.py`: linhas das cordas e barras de compasso por morfologia (OpenCV), números pelo reconhecedor do RapidOCR (ONNX Runtime, no computador), e a página resultante vai para a leitura de tab gravada que já existia. Ritmo pelo espaçamento; aviso no relatório para conferir. Nos 12 PDFs de teste desenhados como imagem: 99,9 % das notas encontradas, 99 % com o traste certo.
- [ ] **Fase 1: tab em texto numa imagem** (`e|--0--3h5--|`): não tem linhas das cordas desenhadas, por isso a fase 2 não a encontra. Precisa da deteção de texto do RapidOCR (posição de cada carácter) e da leitura de tab em texto atual.
- [x] **Ritmo desenhado numa imagem**: hastes, barras, meias-barras, bandeiras, pontos e pausas na pauta, entregues ao leitor de ritmo dos PDFs vetoriais (96,5 % dos compassos iguais ao PDF nos 13 de teste; 100 % na Jet Lag).
- [x] **Fase 3: técnicas desenhadas numa imagem**: bends (com release e pre-bend), slides, ligaduras, arcos de legato e vibrato.
- [x] **Quiálteras numa imagem** (o "3" por baixo das barras, ou num parêntese recto): lidas como nos PDFs, para 3, 5, 6 e 7.
- [x] **Nomes das secções numa imagem** (Intro, Verse, Chorus… por cima da pauta): lidos quando têm uma palavra conhecida (Intro, Verse, Chorus, Bridge, Solo, Riff, Outro, Refrão…); uma imagem não diz o que é negrito.
- [ ] **Vários prints na mesma track**: hoje uma imagem é uma track; vários prints da mesma parte têm de ir num PDF.
- [x] **Título, artista e BPM de uma imagem**: lidos do texto por cima da primeira pauta (deteção + reconhecimento de texto do RapidOCR), com a afinação.
- [x] **Compasso de uma imagem**: os dois números grandes na pauta (no início ou numa mudança), lidos só como dígitos.

## Ligação ao RockForge

- [x] **Comparação RockForge ↔ alphaTab:** skill `rockforge-alphatab-check`. Encontrou o let ring perdido nos `.gp` (RockForge a566e91).
- [x] **Teste de ponta a ponta até ao chart do Rocksmith:** RockForge `tests/test_gp_to_chart.py`, de GP5 até XML e SNG, verificado também com o September. Encontrou o bend comprimido quando a nota é encurtada e a curva perdida ao reler o XML (RockForge cdbdd97). Sem o jogo, que não corre aqui.
- [x] **Bends de 3 pontos como no alphaTab** (RockForge + PDF-to-GP5). "Sobe até meio da nota e fica" passa a subir ao longo da nota toda, e o mesmo nos pre-bends com release. No Rocksmith a subida fica como um único ponto no fim da nota, sem ponto no início. A skill `rockforge-alphatab-check` compara agora também a forma do bend.
- [x] **Pre-bend simples como no alphaTab** (RockForge): fica dobrado desde o início da nota, em vez de uma subida. Por testar no jogo.
- [ ] **Bends de 4 pontos que não são bend + release** (ex.: sobe e fica, com dois pontos no meio): o alphaTab também os simplifica; o RockForge usa a curva do ficheiro. Não aparecem nos ficheiros que este programa gera.

## Aplicação (PDF-to-GP5)

- [x] **Biblioteca: levar músicas para outro computador** (exportar e importar num ZIP).
- [x] **Biblioteca: botão para abrir a pasta da música.**
- [ ] **PDFs com linhas de número de cordas diferente** (7 cordas, baixo): hoje essas linhas são ignoradas, com aviso.
