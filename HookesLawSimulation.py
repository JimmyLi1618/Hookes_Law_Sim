import pygame
import math
import random

def safe_int(v):
    if v is None or not math.isfinite(v):
        return 0
    return int(v)

class Vector:
    def __init__(self, x=0.0, y=0.0):
        self.x = float(x)
        self.y = float(y)

    def __add__(self, o): return Vector(self.x+o.x, self.y+o.y)
    def __sub__(self, o): return Vector(self.x-o.x, self.y-o.y)
    def __mul__(self, s): return Vector(self.x*s, self.y*s)
    def __rmul__(self, s): return Vector(self.x*s, self.y*s)
    def __iadd__(self, o):
        self.x += o.x
        self.y += o.y
        return self

    def dot(self, o): return self.x*o.x + self.y*o.y
    def mag(self): return math.sqrt(self.x*self.x + self.y*self.y)

    def norm(self):
        m = self.mag()
        if m == 0 or not math.isfinite(m): return Vector(0, 0)
        return Vector(self.x/m, self.y/m)

    def tuple(self): return (safe_int(self.x), safe_int(self.y))


class Particle:
    def __init__(self, pos, color):
        self.pos = pos
        self.vel = Vector(0, 0)
        self.acc = Vector(0, 0)
        self.mass = 1
        self.r = 5
        self.color = color
        self.pinned = False

    def apply(self, f):
        if self.pinned:
            return
        force = f * (1 / self.mass)
        self.acc.x += force.x
        self.acc.y += force.y

    def update(self, dt):
        if self.pinned:
            return
        DAMPING = 0.98
        self.vel.x += self.acc.x * dt
        self.vel.y += self.acc.y * dt
        self.vel.x *= DAMPING
        self.vel.y *= DAMPING
        self.pos.x += self.vel.x * dt
        self.pos.y += self.vel.y * dt
        self.acc = Vector(0, 0)

    def draw(self, s):
        speed = self.vel.mag()
        glow_r = min(255, int(speed * 0.5))
        glow_color = (
            min(255, self.color[0] + glow_r // 2),
            max(0, self.color[1] - glow_r // 3),
            min(255, self.color[2])
        )
        pygame.draw.circle(s, glow_color, self.pos.tuple(), self.r)


class Spring:
    def __init__(self, a, b, rest, k=150):
        self.a = a
        self.b = b
        self.rest = rest
        self.k = k

    def apply(self):
        d = Vector(self.b.pos.x - self.a.pos.x, self.b.pos.y - self.a.pos.y)
        dist = math.sqrt(d.x*d.x + d.y*d.y)
        if dist == 0 or not math.isfinite(dist): return

        dir_x = d.x / dist
        dir_y = d.y / dist
        stretch = dist - self.rest
        force_mag = self.k * stretch  # fixed sign

        fx = dir_x * force_mag
        fy = dir_y * force_mag

        self.a.apply(Vector(fx, fy))
        self.b.apply(Vector(-fx, -fy))

    def stress(self):
        d = Vector(self.b.pos.x - self.a.pos.x, self.b.pos.y - self.a.pos.y)
        dist = d.mag()
        return abs(dist - self.rest) / max(self.rest, 1)

    def draw(self, s):
        ax, ay = self.a.pos.x, self.a.pos.y
        bx, by = self.b.pos.x, self.b.pos.y
        if not (math.isfinite(ax) and math.isfinite(ay) and math.isfinite(bx) and math.isfinite(by)):
            return
        st = min(1.0, self.stress() * 4)
        r = int(80 + 175 * st)
        g = int(180 * (1 - st))
        b_val = int(220 * (1 - st * 0.7))
        pygame.draw.line(s, (r, g, b_val), (int(ax), int(ay)), (int(bx), int(by)), 1)


class SoftBody:
    def __init__(self, x, y, rows, cols, spacing, color):
        self.particles = []
        self.springs = []
        self.color = color
        self._build(x, y, rows, cols, spacing)

    def _build(self, x, y, rows, cols, spacing):
        grid = []
        for i in range(rows):
            row = []
            for j in range(cols):
                p = Particle(Vector(x + j * spacing, y + i * spacing), self.color)
                self.particles.append(p)
                row.append(p)
            grid.append(row)

        for i in range(rows):
            for j in range(cols):
                if j < cols - 1:
                    self.springs.append(Spring(grid[i][j], grid[i][j+1], spacing))
                if i < rows - 1:
                    self.springs.append(Spring(grid[i][j], grid[i+1][j], spacing))

        for i in range(rows - 1):
            for j in range(cols - 1):
                d = spacing * math.sqrt(2)
                self.springs.append(Spring(grid[i][j], grid[i+1][j+1], d))
                self.springs.append(Spring(grid[i+1][j], grid[i][j+1], d))

    def center(self):
        if not self.particles:
            return Vector(0, 0)
        cx = sum(p.pos.x for p in self.particles) / len(self.particles)
        cy = sum(p.pos.y for p in self.particles) / len(self.particles)
        return Vector(cx, cy)


class Engine:
    def __init__(self):
        self.bodies = []
        self.g = Vector(0, 200)

        # Mouse grab state
        self.grabbed_particle = None
        self.grab_body = None
        self.mouse_pos = Vector(0, 0)
        self.prev_mouse_pos = Vector(0, 0)

    def add_body(self, body):
        self.bodies.append(body)

    def find_closest_particle(self, mx, my, radius=30):
        best = None
        best_body = None
        best_dist = radius
        for body in self.bodies:
            for p in body.particles:
                dx = p.pos.x - mx
                dy = p.pos.y - my
                dist = math.sqrt(dx*dx + dy*dy)
                if dist < best_dist:
                    best_dist = dist
                    best = p
                    best_body = body
        return best, best_body

    def on_mouse_down(self, mx, my):
        p, body = self.find_closest_particle(mx, my)
        if p:
            self.grabbed_particle = p
            self.grab_body = body
            p.pinned = True

    def on_mouse_up(self, mx, my):
        if self.grabbed_particle:
            p = self.grabbed_particle
            p.pinned = False
            # Give it throw velocity based on mouse movement
            dx = self.mouse_pos.x - self.prev_mouse_pos.x
            dy = self.mouse_pos.y - self.prev_mouse_pos.y
            p.vel.x = dx * 60
            p.vel.y = dy * 60
            self.grabbed_particle = None
            self.grab_body = None

    def on_mouse_move(self, mx, my):
        self.prev_mouse_pos = Vector(self.mouse_pos.x, self.mouse_pos.y)
        self.mouse_pos = Vector(mx, my)
        if self.grabbed_particle:
            self.grabbed_particle.pos.x = float(mx)
            self.grabbed_particle.pos.y = float(my)
            self.grabbed_particle.vel = Vector(0, 0)

    def update(self, dt, W, H):
        for body in self.bodies:
            for p in body.particles:
                p.apply(self.g)
            for sp in body.springs:
                sp.apply()
            for p in body.particles:
                p.update(dt)
                if p.pinned:
                    continue
                if p.pos.x < p.r:
                    p.pos.x = p.r
                    p.vel.x *= -0.5
                if p.pos.x > W - p.r:
                    p.pos.x = W - p.r
                    p.vel.x *= -0.5
                if p.pos.y < p.r:
                    p.pos.y = p.r
                    p.vel.y *= -0.5
                if p.pos.y > H - p.r:
                    p.pos.y = H - p.r
                    p.vel.y *= -0.5

    def draw(self, s):
        for body in self.bodies:
            for sp in body.springs:
                sp.draw(s)
            for p in body.particles:
                p.draw(s)

        # Draw grab indicator
        if self.grabbed_particle:
            gp = self.grabbed_particle
            pygame.draw.circle(s, (255, 255, 100), gp.pos.tuple(), gp.r + 4, 2)


# ── Main ──────────────────────────────────────────────────────────────────────

W, H = 800, 600

pygame.init()
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Soft Body Simulation")
clock = pygame.time.Clock()
font = pygame.font.SysFont("monospace", 13)

engine = Engine()

BODY_CONFIGS = [
    (150, 80,  5, 5, 28, (0,  200, 255)),
    (400, 60,  6, 6, 24, (255, 120, 50)),
    (600, 100, 4, 7, 26, (80,  255, 150)),
    (250, 350, 5, 4, 30, (220, 80,  255)),
]

for (bx, by, rows, cols, spacing, color) in BODY_CONFIGS:
    engine.add_body(SoftBody(bx, by, rows, cols, spacing, color))

running = True
while running:
    dt = min(clock.tick(60) / 1000, 0.033)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            engine.on_mouse_down(*event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            engine.on_mouse_up(*event.pos)
        elif event.type == pygame.MOUSEMOTION:
            engine.on_mouse_move(*event.pos)
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
            # Reset: rebuild all bodies
            engine.bodies.clear()
            for (bx, by, rows, cols, spacing, color) in BODY_CONFIGS:
                engine.add_body(SoftBody(bx, by, rows, cols, spacing, color))

    screen.fill((15, 15, 25))

    engine.update(dt, W, H)
    engine.draw(screen)

    # HUD
    label = font.render("Click+drag to grab  |  R to reset", True, (80, 80, 100))
    screen.blit(label, (10, H - 22))

    pygame.display.flip()

pygame.quit()