# main.py
import arcade
from game import Game

if __name__ == "__main__":
    app = Game()
    app.setup()
    arcade.run()
