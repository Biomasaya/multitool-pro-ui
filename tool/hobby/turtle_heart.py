# turtle_heart.py
import turtle
import math

screen = turtle.Screen()
screen.bgcolor("black")

t = turtle.Turtle()
t.hideturtle()
t.speed(0)
t.pencolor("red")
t.pensize(2)

def draw_heart(scale):
    t.penup()
    points = []
    for deg in range(0, 361, 2):
        rad = math.radians(deg)
        x = scale * 16 * (math.sin(rad)) ** 3
        y = scale * (13 * math.cos(rad) - 5 * math.cos(2 * rad) - 2 * math.cos(3 * rad) - math.cos(4 * rad))
        points.append((x, y))
    t.goto(points[0])
    t.pendown()
    for p in points:
        t.goto(p)
    t.penup()

for i in range(1, 16):
    draw_heart(i)

turtle.done()
