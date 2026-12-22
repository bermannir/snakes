import base64, sys, pygame, pygame.freetype
pygame.init()
import main
from PIL import ImageGrab, Image
print("SDL", pygame.get_sdl_version(), "TTF", pygame.font.get_sdl_ttf_version())
print("bidi used:", main._bidi)
for n in "arial,segoeui,tahoma,david,dejavusans".split(","):
    print(n, pygame.font.match_font(n, bold=True))
scr = pygame.display.set_mode((900, 300))
scr.fill((30, 60, 90))
w = "\u05e9\u05dc\u05d5\u05dd \u05e2\u05d5\u05dc\u05dd 12 abc"
f = main.font(36)
print("metrics", f.metrics(w[:4]))
scr.blit(pygame.font.SysFont("arial", 20).render("raw / heb() / letters one by one, raw order", True, (255,255,255)), (10, 5))
scr.blit(f.render(w, True, (255,255,255)), (10, 40))
scr.blit(f.render(main.heb(w), True, (255,255,0)), (10, 100))
x = 10
for ch in w:
    g = f.render(ch, True, (0,255,0)); scr.blit(g, (x, 160)); x += g.get_width()
pygame.image.save(scr, "a.png")
im = Image.open("a.png").convert("P", palette=Image.ADAPTIVE, colors=8); im.save("a.png")
b = base64.b64encode(open("a.png","rb").read()).decode()
for i in range(0, len(b), 200): print("IMGA:" + b[i:i+200])
