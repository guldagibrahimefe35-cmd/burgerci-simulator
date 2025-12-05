# burger_drag_build.py
import pygame, random, sys
pygame.init()

# ---- SETTINGS ----
W, H = 1280, 900
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Burgame")

FPS = 60
clock = pygame.time.Clock()

# ---- COLORS & FONTS ----
WHITE = (255,255,255)
BLACK = (0,0,0)
BG = (240,230,200)
GRAY = (180,180,180)
DARK = (50,50,50)
BROWN = (160,110,60)
GREEN = (100,200,100)
RED = (220,80,80)
YELLOW = (240,200,80)
ORANGE = (240,140,30)
BLUE = (90,150,220)

font = pygame.font.SysFont("arial", 18)
font_big = pygame.font.SysFont("arial", 28)

# ---- GAME DATA ----
# ingredient key -> (display name, color)
INGREDIENTS = {
    "M": ("Marul", GREEN),
    "T": ("Et", (170,80,60)),
    "P": ("Peynir", YELLOW),
    "O": ("Soğan", (220,220,240))
}
ING_KEYS = list(INGREDIENTS.keys())

# positions for ingredient bins (top row)
BIN_START_X = 120
BIN_Y = 60
BIN_GAP = 140

# preparation area (right-bottom)
PREP_BOX = pygame.Rect(W-320, H-220, 260, 180)
PLATE_POS = (PREP_BOX.centerx, PREP_BOX.centery - 10)

# customer slots (middle)
SLOT_Y = H//2
SLOT_COUNT = 4
SLOT_XS = [ (W//(SLOT_COUNT+1))*(i+1) for i in range(SLOT_COUNT) ]

# spawn settings
SPAWN_INTERVAL = 90
spawn_timer = 0

money = 0
served_total = 0
next_cust_id = 1

# ---- CLASSES ----
class IngredientSprite:
    """A transient ingredient you drag from bin; if dropped on prep area, it becomes part of stack."""
    def __init__(self, key, pos):
        self.key = key
        self.name, self.color = INGREDIENTS[key]
        self.x, self.y = pos
        self.w, self.h = 80, 30
        self.dragging = True
        self.offset_x = 0
        self.offset_y = 0

    def draw(self, surf):
        rect = pygame.Rect(self.x - self.w//2, self.y - self.h//2, self.w, self.h)
        pygame.draw.rect(surf, self.color, rect, border_radius=8)
        pygame.draw.rect(surf, BLACK, rect, 2, border_radius=8)
        txt = font.render(self.name, True, BLACK)
        surf.blit(txt, (rect.centerx - txt.get_width()//2, rect.centery - txt.get_height()//2))

    def get_rect(self):
        return pygame.Rect(self.x - self.w//2, self.y - self.h//2, self.w, self.h)

class BurgerStack:
    """Stack of ingredient keys placed on the plate (not yet a draggable burger)."""
    def __init__(self, base_pos):
        self.layers = []  # bottom-first (['E', 'T', ...]) but we use allowed keys
        self.base_x, self.base_y = base_pos  # center of plate
        self.layer_h = 12

    def add_layer(self, key):
        self.layers.append(key)

    def clear(self):
        self.layers = []

    def draw(self, surf):
        # draw plate
        px, py = self.base_x, self.base_y + 24
        pygame.draw.ellipse(surf, (220,220,220), (px-90, py-6, 180, 24))
        # draw stack bottom-up
        off = 0
        for key in self.layers:
            color = INGREDIENTS[key][1]
            r = pygame.Rect(px-70, self.base_y + 20 - off, 140, 10)
            pygame.draw.rect(surf, color, r, border_radius=6)
            pygame.draw.rect(surf, BLACK, r, 1, border_radius=6)
            off += self.layer_h
        # top bun placeholder (if stack not empty)
        if self.layers:
            topbun = pygame.Rect(px-70, self.base_y + 20 - off, 140, 14)
            pygame.draw.rect(surf, (210,160,90), topbun, border_radius=8)
            pygame.draw.rect(surf, BLACK, topbun, 1, border_radius=8)

    def is_empty(self):
        return len(self.layers) == 0

    def get_ingredients(self):
        # represent as list top->bottom for matching customers in same order we built
        return list(self.layers)

class DraggableBurger:
    """A completed burger made from prep stack. Can be dragged to customers."""
    def __init__(self, ingredients, pos):
        self.ingredients = list(ingredients)
        self.x, self.y = pos
        self.w = 160
        self.h = 40
        self.dragging = False
        self.offset_x = 0
        self.offset_y = 0

    def draw(self, surf):
        x, y = int(self.x), int(self.y)
        # plate
        pygame.draw.rect(surf, (220,220,220), (x - self.w//2 - 6, y + 28, self.w + 12, 8), border_radius=6)
        # bottom bun
        pygame.draw.rect(surf, (210,160,90), (x - self.w//2, y + 20, self.w, 12), border_radius=8)
        off = 0
        for k in self.ingredients:
            color = INGREDIENTS[k][1]
            pygame.draw.rect(surf, color, (x - self.w//2 + 8, y + 4 - off, self.w - 16, 10), border_radius=6)
            off += 10
        # top bun
        pygame.draw.rect(surf, (210,160,90), (x - self.w//2, y - 6 - off, self.w, 12), border_radius=8)
        pygame.draw.rect(surf, BLACK, (x - self.w//2, y - 6 - off, self.w, 12 + off + 12), 2, border_radius=10)
        # small label
        txt = font.render(" + ".join([INGREDIENTS[k][0] for k in self.ingredients]), True, BLACK)
        surf.blit(txt, (x - txt.get_width()//2, y + 36))

    def get_rect(self):
        return pygame.Rect(int(self.x - self.w//2), int(self.y - 46), self.w, 80 + 40)

class Customer:
    def __init__(self, cid, slot, typ="normal"):
        self.id = cid
        self.slot = slot
        self.typ = typ
        self.x = SLOT_XS[slot]
        self.y = SLOT_Y
        if typ == "motor":
            self.x = -80
            self.vx = random.uniform(8, 12)
            self.state = "riding"
        else:
            self.vx = 0
            self.state = "arrived"
        self.order = random.sample(ING_KEYS, random.choice([2,3]))
        self.max_patience = random.randint(500, 900)
        self.patience = self.max_patience

    def update(self):
        if self.state == "riding":
            self.x += self.vx
            if self.x >= SLOT_XS[self.slot] - 10:
                self.vx *= 0.25
                if abs(self.vx) < 0.6:
                    self.vx = 0
                    self.x = SLOT_XS[self.slot]
                    self.state = "arrived"
        elif self.state == "arrived":
            self.patience -= 1

    def draw(self, surf, selected=False):
        cx, cy = int(self.x), int(self.y)
        # motor visuals if riding/was motor
        if self.typ == "motor":
            mx = cx - 60
            pygame.draw.circle(surf, DARK, (mx, cy + 42), 18)
            pygame.draw.circle(surf, DARK, (mx + 55, cy + 42), 18)
            pygame.draw.rect(surf, (40,40,40), (mx + 12, cy + 12, 60, 20), border_radius=6)
        # body
        pygame.draw.rect(surf, BROWN, (cx - 25, cy + 30, 50, 66), border_radius=8)
        pygame.draw.circle(surf, YELLOW, (cx, cy), 26)
        pygame.draw.circle(surf, BLACK, (cx - 8, cy - 4), 4)
        pygame.draw.circle(surf, BLACK, (cx + 8, cy - 4), 4)
        pygame.draw.rect(surf, BLACK, (cx - 8, cy + 8, 16, 2))
        if selected:
            pygame.draw.circle(surf, BLUE, (cx, cy), 32, 3)
        # patience bar
        ratio = max(self.patience / self.max_patience, 0)
        bar_w = 70
        bx = cx - bar_w // 2
        by = cy + 30 + 66 + 6
        pygame.draw.rect(surf, GRAY, (bx, by, bar_w, 9), border_radius=5)
        pygame.draw.rect(surf, GREEN if ratio > 0.4 else RED, (bx, by, int(bar_w * ratio), 9), border_radius=5)
        # thought bubble
        bw, bh = 170, 48
        bleft = cx - bw // 2
        btop = cy - 100
        pygame.draw.rect(surf, WHITE, (bleft, btop, bw, bh), border_radius=12)
        pygame.draw.rect(surf, BLACK, (bleft, btop, bw, bh), 2, border_radius=12)
        txt = font.render(" + ".join([INGREDIENTS[k][0] for k in self.order]), True, BLACK)
        surf.blit(txt, (bleft + (bw - txt.get_width()) // 2, btop + (bh - txt.get_height()) // 2))

    def rect(self):
        cx, cy = int(self.x), int(self.y)
        return pygame.Rect(cx - 40, cy - 40, 80, 140)

# ---- GAME STATE ----
customers = []
draggable_ingredient = None   # one ingredient picked from bin, not yet placed
prep_stack = BurgerStack(PLATE_POS)
completed_burgers = []        # list of DraggableBurger
dragged_burger = None
selected_slot = 0

def spawn_customer():
    global next_cust_id
    used_slots = [c.slot for c in customers]
    free = [i for i in range(SLOT_COUNT) if i not in used_slots]
    if not free:
        return
    s = random.choice(free)
    typ = random.choices(["motor", "normal"], weights=(0.45,0.55))[0]
    cust = Customer(next_cust_id, s, typ)
    customers.append(cust)
    next_cust_id += 1

# spawn initial
for _ in range(SLOT_COUNT):
    spawn_customer()

# compute bin rects
bin_rects = []
for i, k in enumerate(ING_KEYS):
    x = BIN_START_X + i * BIN_GAP
    r = pygame.Rect(x - 40, BIN_Y - 24, 80, 48)
    bin_rects.append((k, r))

# table item visuals (left-bottom)
table_items = [
    ("Ekmek Tabla", pygame.Rect(20, H - 160, 120, 60)),
]

message = ""
msg_timer = 0

# ---- HELPERS ----
def point_in_rect(point, rect):
    x, y = point
    return rect.left <= x <= rect.right and rect.top <= y <= rect.bottom

def serve_burger_to_customer(burger, cust):
    global money, served_total, message, msg_timer
    if burger.ingredients == cust.order:
        money += 10
        message = "✅ Doğru sipariş!"
    else:
        money -= 5
        message = "❌ Yanlış sipariş!"
    msg_timer = 90
    served_total += 1
    if cust in customers: customers.remove(cust)
    if burger in completed_burgers: completed_burgers.remove(burger)
    spawn_customer()

# ---- MAIN LOOP ----
running = True
while running:
    dt = clock.tick(FPS)
    mx, my = pygame.mouse.get_pos()

    # EVENTS
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
            break
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                running = False
                break
            if event.key == pygame.K_1:
                selected_slot = 0
            if event.key == pygame.K_2:
                selected_slot = 1
            if event.key == pygame.K_3:
                selected_slot = 2
            if event.key == pygame.K_4:
                selected_slot = 3
            # SPACE to finalize stack into draggable burger (only if stack not empty)
            if event.key == pygame.K_SPACE:
                if not prep_stack.is_empty():
                    b = DraggableBurger(prep_stack.get_ingredients(), PLATE_POS)
                    completed_burgers.append(b)
                    prep_stack.clear()
            # clear stack
            if event.key == pygame.K_c:
                prep_stack.clear()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # check bins first: spawn a draggable ingredient from bin if clicked
            picked = False
            for key, rect in bin_rects:
                if rect.collidepoint((mx, my)):
                    draggable_ingredient = IngredientSprite(key, (mx, my))
                    draggable_ingredient.offset_x = mx - draggable_ingredient.x
                    draggable_ingredient.offset_y = my - draggable_ingredient.y
                    picked = True
                    break
            # if not bin, check completed burgers top-down for dragging
            if not picked:
                for b in reversed(completed_burgers):
                    if b.get_rect().collidepoint((mx, my)):
                        dragged_burger = b
                        b.dragging = True
                        b.offset_x = mx - b.x
                        b.offset_y = my - b.y
                        break
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            # finish ingredient drag
            if 'draggable_ingredient' in locals() and draggable_ingredient:
                # dropped on prep box?
                if PREP_BOX.collidepoint((mx, my)):
                    # snap into stack
                    prep_stack.add_layer(draggable_ingredient.key)
                # otherwise do nothing (discard)
                draggable_ingredient = None
            # finish burger drag
            if dragged_burger:
                # check collision with any customer
                dropped_on = None
                for c in customers:
                    if c.rect().colliderect(dragged_burger.get_rect()):
                        dropped_on = c
                        break
                if dropped_on:
                    serve_burger_to_customer(dragged_burger, dropped_on)
                dragged_burger.dragging = False
                dragged_burger = None

    # MOUSE MOTION: update dragging positions
    if 'draggable_ingredient' in locals() and draggable_ingredient and pygame.mouse.get_pressed()[0]:
        draggable_ingredient.x = mx - draggable_ingredient.offset_x
        draggable_ingredient.y = my - draggable_ingredient.offset_y

    if 'dragged_burger' in locals() and dragged_burger and pygame.mouse.get_pressed()[0]:
        dragged_burger.x = mx - dragged_burger.offset_x
        dragged_burger.y = my - dragged_burger.offset_y

    # UPDATE customers
    for c in customers[:]:
        c.update()
        if c.state == "arrived" and c.patience <= 0:
            # customer leaves silently (penalty optional)
            message = f"⏰ Müşteri {c.id} sabrı bitti."
            msg_timer = 90
            customers.remove(c)
            spawn_customer()

    # spawn timer
    spawn_timer += 1
    if spawn_timer >= SPAWN_INTERVAL:
        spawn_timer = 0
        spawn_customer()

    # DRAW
    screen.fill(BG)

    # draw bins
    for i, (key, rect) in enumerate(bin_rects):
        pygame.draw.rect(screen, INGREDIENTS[key][1], rect, border_radius=8)
        pygame.draw.rect(screen, BLACK, rect, 2, border_radius=8)
        name_txt = font.render(INGREDIENTS[key][0], True, BLACK)
        screen.blit(name_txt, (rect.centerx - name_txt.get_width()//2, rect.centery - name_txt.get_height()//2))

    # draw table items
    for label, r in table_items:
        pygame.draw.rect(screen, ORANGE, r, border_radius=8)
        pygame.draw.rect(screen, BLACK, r, 2, border_radius=8)
        screen.blit(font.render(label, True, BLACK), (r.centerx - 20, r.centery - 8))

    # draw customers
    for i in range(SLOT_COUNT):
        # placeholder slot if empty
        cust = next((x for x in customers if x.slot == i), None)
        if cust:
            cust.draw(screen, selected=(i==selected_slot))
        else:
            # empty seat visual
            sx = SLOT_XS[i]
            pygame.draw.rect(screen, GRAY, (sx - 30, SLOT_Y + 30, 60, 80), border_radius=8)
            txt = font.render("Boş", True, DARK)
            screen.blit(txt, (sx - txt.get_width()//2, SLOT_Y + 120))

    # draw prep box (plate area)
    pygame.draw.rect(screen, WHITE, PREP_BOX, border_radius=12)
    pygame.draw.rect(screen, BLACK, PREP_BOX, 2, border_radius=12)
    screen.blit(font.render("Hazırlık Alanı - Menü: kutudan sürükle", True, BLACK), (PREP_BOX.x + 10, PREP_BOX.y + 8))

    # draw stack on plate
    prep_stack.draw(screen)

    # draw completed burgers (below stack)
    for b in completed_burgers:
        b.draw(screen)

    # draw draggable ingredient (on top)
    if 'draggable_ingredient' in locals() and draggable_ingredient:
        draggable_ingredient.draw(screen)

    # highlight plate region when dragging ingredient
    if 'draggable_ingredient' in locals() and draggable_ingredient:
        if PREP_BOX.collidepoint((mx, my)):
            pygame.draw.rect(screen, BLUE, PREP_BOX, 4, border_radius=12)

    # HUD
    hud = f"Para: {money}$   Servis: {served_total}   (SPACE: oluştur, C: temizle)"
    screen.blit(font_big.render(hud, True, DARK), (20, 12))

    # message
    if msg_timer > 0:
        screen.blit(font_big.render(message, True, RED), (W//2 - 200, H - 80))
        msg_timer -= 1

    pygame.display.flip()

pygame.quit()
sys.exit()
