# clawd-gorseller

Claude RPC'nin Discord kartı ve yerel paneli için Clawd GIF'leri. Görsel boyutu (1080×1080) aynı, maskot büyütüldü (piksel ızgarasına uygun, NEAREST).

Kaynak: [rar-file/claude-rpc](https://github.com/rar-file/claude-rpc) (MIT, © Archer Simmons) aracının kullandığı orijinal GIF'ler.

`sahne/sahne-<durum>-<0..7>.gif` (640×640): Clawd'ın arkasında piksel sahne; durumlar working, thinking, notification, idle, shipped, sondaki sayı ay evresi (0 yeni ay, 4 dolunay).

Sahneleri `python arac/sahne_ciz.py` üretir (yalnız Pillow ister, Clawd'ı yukarıdaki GIF'lerden keser).
