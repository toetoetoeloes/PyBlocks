import tkinter as tk
import tkinter.ttk as ttk  # Import ttk for themed widgets
import random
import time
import tkinter.messagebox 

# --- Game Constants ---
GRID_WIDTH = 10
GRID_HEIGHT = 20
BLOCK_SIZE = 30  # Initial block size
INITIAL_DELAY_MS = 1000  

# --- Font and Preview Sizing ---
LABEL_FONT_SIZE = 16 # Base font size for info labels
# Calculate Preview Block Size as a function of the font size
PREVIEW_BLOCK_SIZE = LABEL_FONT_SIZE + 4 
PREVIEW_GRID_SIZE = 4 # The preview area is 4x4 blocks

# Animation Timings
ANIMATION_PAUSE_MS = 300 # Time the full line is displayed before wiping starts
ANIMATION_WIPE_MS = 50  # Speed of column wipe (in milliseconds)

# Tetris blocks (shapes) and their corresponding colors.
# SHAPES uses tuples of 16-bit unsigned integers. 
SHAPES = {
    'I': (3840, 17476),
    'J': (36352, 25664, 3616, 17600),
    'L': (11776, 17504, 3712, 50240),
    'O': (26112,),
    'S': (27648, 35904),
    'T': (19968, 17984, 3648, 19520),
    'Z': (50688, 9792)
}

COLORS = {
    'I': 'cyan',
    'J': 'blue',
    'L': 'orange',
    'O': 'yellow',
    'S': 'green',
    'T': 'purple',
    'Z': 'red',
    'empty': 'gray20' 
}

class PiecePreview:
    """
    Manages the creation and drawing of the next piece on a small dedicated canvas.
    """
    def __init__(self, master, block_size):
        self.block_size = block_size
        self.rows = PREVIEW_GRID_SIZE
        self.cols = PREVIEW_GRID_SIZE
        
        self.canvas_width = self.cols * self.block_size
        self.canvas_height = self.rows * self.block_size
        
        self.canvas = tk.Canvas(
            master,  
            width=self.canvas_width, 
            height=self.canvas_height, 
            bg='gray15', # Dark background for contrast
            highlightthickness=1,
            highlightbackground='gray50'
        )
        # IDs for the blocks making up the preview piece
        self.piece_rect_ids = []
        
        self._draw_grid_lines()
        
    def _draw_grid_lines(self):
        """Draws faint grid lines for context."""
        GRID_LINE_COLOR = 'gray25'
        bs = self.block_size
        for col in range(1, self.cols):
            x = col * bs
            self.canvas.create_line(x, 0, x, self.canvas_height, fill=GRID_LINE_COLOR)
        for row in range(1, self.rows):
            y = row * bs
            self.canvas.create_line(0, y, self.canvas_width, y, fill=GRID_LINE_COLOR)
        
    def _get_shape_coords(self, shape_data, rotation):
        """Calculates relative 4x4 coordinates for a piece at rotation 0,0."""
        coords = []
        shape_int = shape_data[rotation % len(shape_data)]
        
        for j in range(16):
            if (shape_int >> (15 - j)) & 1:
                col = j % 4
                row = j // 4
                coords.append((row, col))
        return coords

    def draw_piece(self, shape_data, piece_key):
        """
        Clears the canvas and draws the next piece, centered horizontally and vertically
        within the 4x4 preview area.
        """
        # Clear previous piece
        for piece_id in self.piece_rect_ids:
            self.canvas.delete(piece_id)
        self.piece_rect_ids = []
        
        if not shape_data:
            return

        coords = self._get_shape_coords(shape_data, 0)
        
        # Determine the bounding box of the piece in the 4x4 grid
        min_r = min(r for r, c in coords)
        max_r = max(r for r, c in coords)
        min_c = min(c for r, c in coords)
        max_c = max(c for r, c in coords)
        
        # Calculate size of the piece (width/height in blocks)
        piece_height = max_r - min_r + 1
        piece_width = max_c - min_c + 1

        # Calculate offset to center the piece in the 4x4 grid
        center_x_offset = (self.cols - piece_width) // 2
        center_y_offset = (self.rows - piece_height) // 2
        
        bs = self.block_size
        color = COLORS[piece_key]

        for r, c in coords:
            # Shift the coordinates to center and normalize to 0-3
            norm_r = r - min_r
            norm_c = c - min_c
            
            # Apply centering offset
            final_r = norm_r + center_y_offset
            final_c = norm_c + center_x_offset
            
            x1 = final_c * bs
            y1 = final_r * bs
            x2 = x1 + bs
            y2 = y1 + bs
            
            rect_id = self.canvas.create_rectangle(
                x1, y1, x2, y2, 
                fill=color, 
                outline='gray40'
            )
            self.piece_rect_ids.append(rect_id)

class Game:
    """Manages the Tetris game logic, grid state, scoring, piece movement, AND the drawing of the main game grid."""
    
    def __init__(self, master, piece_preview_ref):
        self.master = master
        self.piece_preview = piece_preview_ref # Reference to the preview window
        self.grid = [['empty'] * GRID_WIDTH for _ in range(GRID_HEIGHT)]
        self.current_piece = None 
        self.next_piece = None 
        self.piece_x = 0
        self.piece_y = 0
        self.rotation = 0
        self.score = 0
        self.lines_cleared = 0
        self.level = 0
        
        self.game_over = False
        self.state = 'PLAYING'          
        self.full_rows = []             
        self.animation_step = 0         
        self.lines_cleared_batch_count = 0 
        
        # --- Main Grid Graphics ---
        self.block_size = BLOCK_SIZE
        self.offset_x = 0
        self.offset_y = 0
        
        # Graphics IDs
        self.grid_rects = [[None] * GRID_WIDTH for _ in range(GRID_HEIGHT)]
        self.dynamic_piece_ids = []
        self.grid_line_ids = []
        self.background_rect_id = None
        
        self.canvas = self._create_canvas(master)
        self.initialize_graphics()


    def _create_canvas(self, master):
        canvas = tk.Canvas(
            master,  
            width=GRID_WIDTH * self.block_size, 
            height=GRID_HEIGHT * self.block_size, 
            bg='black',
            highlightthickness=0
        )
        return canvas

    def initialize_graphics(self):
        bs = self.block_size
        actual_width = bs * GRID_WIDTH
        actual_height = bs * GRID_HEIGHT
        GRID_LINE_COLOR = 'gray30'
        
        self.canvas.delete(tk.ALL)
        self.grid_rects = [[None] * GRID_WIDTH for _ in range(GRID_HEIGHT)]
        self.grid_line_ids = []
        
        self.background_rect_id = self.canvas.create_rectangle(
            self.offset_x, self.offset_y,
            self.offset_x + actual_width, self.offset_y + actual_height,
            fill=COLORS['empty'], outline=GRID_LINE_COLOR 
        )
        
        for r in range(GRID_HEIGHT):
            for c in range(GRID_WIDTH):
                x1 = c * bs + self.offset_x
                y1 = r * bs + self.offset_y
                x2 = x1 + bs
                y2 = y1 + bs
                
                rect_id = self.canvas.create_rectangle(
                    x1, y1, x2, y2, 
                    fill=COLORS['empty'], 
                    outline='gray40', 
                    tags="grid_cell"
                )
                self.grid_rects[r][c] = rect_id
                
        for col in range(1, GRID_WIDTH):
            x = self.offset_x + col * bs
            y_end = self.offset_y + actual_height
            line_id = self.canvas.create_line(x, self.offset_y, x, y_end, fill=GRID_LINE_COLOR, tags="grid_line")
            self.grid_line_ids.append(line_id)
            
        for row in range(1, GRID_HEIGHT):
            y = self.offset_y + row * bs
            x_end = self.offset_x + actual_width
            line_id = self.canvas.create_line(self.offset_x, y, x_end, y, fill=GRID_LINE_COLOR, tags="grid_line")
            self.grid_line_ids.append(line_id)

    def resize_graphics(self, block_size, offset_x, offset_y):
        self.block_size = block_size
        self.offset_x = offset_x
        self.offset_y = offset_y
        
        bs = self.block_size
        actual_width = bs * GRID_WIDTH
        actual_height = bs * GRID_HEIGHT
        self.canvas.config(width=actual_width, height=actual_height)

        if self.background_rect_id:
            self.canvas.coords(
                self.background_rect_id, 
                offset_x, offset_y, offset_x + actual_width, offset_y + actual_height
            )

        for r in range(GRID_HEIGHT):
            for c in range(GRID_WIDTH):
                rect_id = self.grid_rects[r][c]
                x1 = c * bs + offset_x
                y1 = r * bs + offset_y
                x2 = x1 + bs
                y2 = y1 + bs
                self.canvas.coords(rect_id, x1, y1, x2, y2)

        for line_id in self.grid_line_ids:
            self.canvas.delete(line_id)
        self.grid_line_ids = []
        GRID_LINE_COLOR = 'gray30'
        
        for col in range(1, GRID_WIDTH):
            x = offset_x + col * bs
            y_end = offset_y + actual_height
            line_id = self.canvas.create_line(x, offset_y, x, y_end, fill=GRID_LINE_COLOR, tags="grid_line")
            self.grid_line_ids.append(line_id)
            
        for row in range(1, GRID_HEIGHT):
            y = offset_y + row * bs
            x_end = offset_x + actual_width
            line_id = self.canvas.create_line(offset_x, y, x_end, y, fill=GRID_LINE_COLOR, tags="grid_line")
            self.grid_line_ids.append(line_id)

    def update_static_layer(self):
        wipe_index = GRID_WIDTH - self.animation_step
        
        for r in range(GRID_HEIGHT):
            for c in range(GRID_WIDTH):
                rect_id = self.grid_rects[r][c]
                color_key = self.grid[r][c]
                color = COLORS.get(color_key)
                
                is_animating_row = (self.state == 'ELIMINATING' and self.full_rows and r == self.full_rows[0])

                if is_animating_row and c >= wipe_index:
                    self.canvas.itemconfig(rect_id, fill=COLORS['empty'], outline=COLORS['empty']) 
                else:
                    self.canvas.itemconfig(rect_id, fill=color, outline='gray40')

    def draw_falling_piece(self):
        for piece_id in self.dynamic_piece_ids:
            self.canvas.delete(piece_id)
        self.dynamic_piece_ids = []
        
        if not self.current_piece or self.state != 'PLAYING':
            return

        coords = self._get_piece_coords(self.piece_x, self.piece_y, self.rotation)
        
        bs = self.block_size
        ox = self.offset_x
        oy = self.offset_y
        
        for r, c in coords:
            x1 = c * bs + ox
            y1 = r * bs + oy
            x2 = x1 + bs
            y2 = y1 + bs
            
            piece_id = self.canvas.create_rectangle(
                x1, y1, x2, y2, 
                fill=self.piece_color, 
                outline='gray40', 
                tag="falling_piece"
            )
            self.dynamic_piece_ids.append(piece_id)
    # --- End Graphics Methods ---


    def new_game(self):
        self.grid = [['empty'] * GRID_WIDTH for _ in range(GRID_HEIGHT)]
        self.current_piece = None
        self.next_piece = None 
        self.piece_x = 0
        self.piece_y = 0
        self.rotation = 0
        self.score = 0
        self.lines_cleared = 0
        self.level = 0
        self.game_over = False
        self.state = 'PLAYING'
        self.full_rows = []
        self.animation_step = 0
        self.lines_cleared_batch_count = 0
        
        return self.new_piece()
    
    def _get_shape_coords(self, shape, rotation, x, y):
        coords = []
        shape_int = shape[rotation % len(shape)]
        
        for j in range(16):
            bit_position = 15 - j
            
            if (shape_int >> bit_position) & 1:
                col = x + j % 4
                row = y + j // 4
                coords.append((row, col))
        return coords
        
    def _get_piece_coords(self, x, y, rotation):
        return self._get_shape_coords(self.current_piece, rotation, x, y)
        

    def new_piece(self):
        # 1. Determine the key for the piece about to fall
        if self.next_piece is None:
            current_shape_key = random.choice(list(SHAPES.keys()))
        else:
            current_shape_key = self.next_piece['key']

        # 2. Set current piece properties
        self.current_piece = SHAPES[current_shape_key]
        self.piece_color = COLORS[current_shape_key]
        self.rotation = 0
        self.piece_x = GRID_WIDTH // 2 - 2 
        self.piece_y = 0
        
        # 3. Generate the NEW next piece 
        next_shape_key = random.choice(list(SHAPES.keys()))
        self.next_piece = {
            'key': next_shape_key,
            'shape': SHAPES[next_shape_key],
            'color': COLORS[next_shape_key]
        }
        
        # Update the preview window
        self.piece_preview.draw_piece(self.next_piece['shape'], self.next_piece['key'])

        if not self._check_collision(self.piece_x, self.piece_y, self.rotation):
            self.game_over = True
            self.state = 'GAME_OVER'
            return False
        return True

    def _check_collision(self, next_x, next_y, next_rotation):
        coords = self._get_piece_coords(next_x, next_y, next_rotation)
        for row, col in coords:
            if not (0 <= col < GRID_WIDTH and 0 <= row < GRID_HEIGHT):
                return False
            if self.grid[row][col] != 'empty':
                return False
        return True

    def move(self, dx, dy):
        next_x = self.piece_x + dx
        next_y = self.piece_y + dy
        if self._check_collision(next_x, next_y, self.rotation):
            self.piece_x = next_x
            self.piece_y = next_y
            return True
        return False

    def rotate(self):
        next_rotation = (self.rotation + 1) % len(self.current_piece)
        if self._check_collision(self.piece_x, self.piece_y, next_rotation):
            self.rotation = next_rotation
            return True
        return False

    def hard_drop(self):
        while self.move(0, 1):
            pass
        self._lock_piece()

    def _lock_piece(self):
        piece_key = [k for k, v in SHAPES.items() if v == self.current_piece][0]
        coords = self._get_piece_coords(self.piece_x, self.piece_y, self.rotation)
        
        for row, col in coords:
            if 0 <= row < GRID_HEIGHT and 0 <= col < GRID_WIDTH:
                self.grid[row][col] = piece_key
        
        lines_to_clear = []
        for i, row in enumerate(self.grid):
            if 'empty' not in row:
                lines_to_clear.append(i)
        
        if lines_to_clear:
            self.state = 'ELIMINATING'
            self.full_rows = sorted(lines_to_clear, reverse=True) 
            self.lines_cleared_batch_count = len(lines_to_clear) 
            self.animation_step = 0 
        else:
            self.current_piece = None
            self.new_piece()

    def finalize_line_clear(self):
        if not self.full_rows:
            self.state = 'PLAYING'
            self.new_piece()
            return
            
        row_index_to_clear = self.full_rows.pop(0) 
        self.grid.pop(row_index_to_clear)
        self.grid.insert(0, ['empty'] * GRID_WIDTH)
        
        self.full_rows = [i + 1 for i in self.full_rows]
            
        if self.full_rows:
            self.state = 'ELIMINATING'
            self.animation_step = 0 
        else:
            lines = self.lines_cleared_batch_count
            self.lines_cleared += lines
            self.score += [0, 40, 100, 300, 1200][lines] 
            self._update_level()
            
            self.lines_cleared_batch_count = 0 
            
            self.state = 'PLAYING'
            self.current_piece = None
            self.new_piece()

    def _update_level(self):
        new_level = self.lines_cleared // 10
        self.level = max(0, new_level)

    def step(self):
        if self.current_piece is None:
            self.new_piece()
            return
            
        if not self.move(0, 1):
            self._lock_piece()


class TetrisApp:
    """Handles the Tkinter GUI and user input."""
    
    def __init__(self, master):
        self.master = master
        master.title("PyBlocks") # Removed (ttk)
        
        self.game = None 
        self.paused = False
        self._game_loop_after_id = None    
        self._animation_loop_after_id = None 
        
        self.create_menu_bar()
        self.bind_hotkeys() 

        # --- GUI Setup ---
        main_frame = ttk.Frame(master, padding="10 10 10 10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 1. Info Panel Setup (Right Side)
        self.info_frame = ttk.Frame(main_frame)
        self.info_frame.pack(side=tk.RIGHT, padx=10, pady=10, fill=tk.Y)
        
        # 2. Next Block Preview Setup (Linked to LABEL_FONT_SIZE)
        preview_label = ttk.Label(self.info_frame, text="NEXT:", font=("Helvetica", LABEL_FONT_SIZE, "bold"))
        preview_label.pack(pady=(10, 5), anchor=tk.N)
        
        self.piece_preview = PiecePreview(self.info_frame, block_size=PREVIEW_BLOCK_SIZE)
        self.piece_preview.canvas.pack(pady=(0, 20), anchor=tk.N)
        
        # 3. Game Logic and Main Grid Canvas Setup (Left Side)
        self.game = Game(main_frame, self.piece_preview) 
        self.game.canvas.pack(side=tk.LEFT, padx=10, pady=10, expand=True, fill=tk.BOTH)
        
        # Bind resize event to the main canvas
        self.game.canvas.bind('<Configure>', self._resize_grid)
        
        # 4. Score/Level Labels (Linked to LABEL_FONT_SIZE)
        ttk.Style().configure("TLabel", font=("Helvetica", LABEL_FONT_SIZE))

        self.score_label = ttk.Label(self.info_frame, text="Score: 0")
        self.score_label.pack(pady=10)

        self.lines_label = ttk.Label(self.info_frame, text="Lines: 0")
        self.lines_label.pack(pady=10)
        
        self.level_label = ttk.Label(self.info_frame, text="Level: 0")
        self.level_label.pack(pady=10)

        # Controls Label (using a smaller, relative font size)
        self.controls_label = ttk.Label(self.info_frame, text="\nControls:\n"
                                                               "Left/Right: Move\n"
                                                               "Up: Rotate\n"
                                                               "Down: Soft Drop\n"
                                                               "Space: Hard Drop\n"
                                                               "P: Pause/Unpause", 
                                                               justify=tk.LEFT,
                                                               font=("Helvetica", LABEL_FONT_SIZE - 6))
        self.controls_label.pack(pady=20)
        
        # --- Input Binding (Game Controls) ---
        master.bind('<Left>', lambda event: self.handle_input(-1, 0))
        master.bind('<Right>', lambda event: self.handle_input(1, 0))
        master.bind('<Up>', lambda event: self.game.rotate() and self.draw_board())
        master.bind('<Down>', lambda event: self.handle_input(0, 1))
        master.bind('<space>', lambda event: self.hard_drop_and_step())
        master.bind('p', lambda event: self.toggle_pause()) 
        
        self.game.new_piece()
        self.draw_board() 
        self.game_loop()

    def create_menu_bar(self):
        menubar = tk.Menu(self.master)
        self.master.config(menu=menubar)
        game_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Game", menu=game_menu, underline=0)
        game_menu.add_command(label="New Game", command=self.start_new_game, accelerator="Ctrl+N", underline=4)
        game_menu.add_command(label="Pause/Unpause", command=self.toggle_pause, accelerator="Ctrl+P", underline=0)
        game_menu.add_separator()
        game_menu.add_command(label="Exit", command=self.exit_game, accelerator="Ctrl+Q", underline=1)
        about_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="About", menu=about_menu, underline=0)
        about_menu.add_command(label="About PyBlocks", command=self.show_about, underline=6) 
        
    def bind_hotkeys(self):
        self.master.bind('<Control-n>', lambda event: self.start_new_game())
        self.master.bind('<Control-p>', lambda event: self.toggle_pause())
        self.master.bind('<Control-q>', lambda event: self.exit_game())

    def _cancel_all_timers(self):
        if self._game_loop_after_id:
            self.master.after_cancel(self._game_loop_after_id)
            self._game_loop_after_id = None
        if self._animation_loop_after_id:
            try:
                self.master.after_cancel(self._animation_loop_after_id)
            except Exception:
                pass 
            self._animation_loop_after_id = None

    def start_new_game(self):
        """Starts a new game and resets the loop."""
        self._cancel_all_timers() 
        
        # Clear any lingering "GAME OVER" text from the previous game.
        self.game.canvas.delete("game_over_text")

        if self.game.new_game():
            self.paused = False
            self.draw_board()
            self.game_loop()

    def exit_game(self):
        self._cancel_all_timers() 
        self.master.quit()
        self.master.destroy()

    def show_about(self):
        tkinter.messagebox.showinfo(
            "About PyBlocks", # Removed (ttk)
            "A falling blocks game generated in Google Gemini."
        )

    def _resize_grid(self, event):
        new_width = event.width
        new_height = event.height
        new_block_size = min(new_width // GRID_WIDTH, new_height // GRID_HEIGHT)
        block_size = max(1, new_block_size)
        
        actual_width = block_size * GRID_WIDTH
        actual_height = block_size * GRID_HEIGHT
        
        offset_x = (new_width - actual_width) // 2
        offset_y = (new_height - actual_height) // 2

        self.game.resize_graphics(block_size, offset_x, offset_y)
        self.draw_board()

    def handle_input(self, dx, dy):
        if self.game.state == 'PLAYING' and not self.paused:
            self.game.move(dx, dy)
            self.draw_board()

    def hard_drop_and_step(self):
        if self.game.state == 'PLAYING' and not self.paused:
            self.game.hard_drop()
            self.draw_board()

    def toggle_pause(self):
        if self.game.state != 'GAME_OVER':
            self.paused = not self.paused
            
            self.game.canvas.delete("pause_text")
            self.game.canvas.delete("game_over_text") 
            self.draw_board() 

            if self.paused:
                bs = self.game.block_size
                ox = self.game.offset_x + (GRID_WIDTH * bs) / 2
                oy = self.game.offset_y + (GRID_HEIGHT * bs) / 2
                
                self.game.canvas.create_text(
                    ox, oy, 
                    text="PAUSED", 
                    font=("Helvetica", self.game.block_size),
                    fill="white",
                    tag="pause_text"
                )
                if self._game_loop_after_id:
                    self.master.after_cancel(self._game_loop_after_id)
                    self._game_loop_after_id = None
            else:
                self.game_loop()

    def draw_board(self):
        """Updates the game state on the main grid and info labels."""
        self.game.update_static_layer()
        self.game.draw_falling_piece()
        
        self.score_label.config(text=f"Score: {self.game.score}")
        self.lines_label.config(text=f"Lines: {self.game.lines_cleared}")
        self.level_label.config(text=f"Level: {self.game.level}")
        
        if self.game.state == 'GAME_OVER':
            # Delete previous instances of "GAME OVER" before redrawing it.
            self.game.canvas.delete("game_over_text") 
            self.game.canvas.delete("pause_text")
            bs = self.game.block_size
            ox = self.game.offset_x + (GRID_WIDTH * bs) / 2
            oy = self.game.offset_y + (GRID_HEIGHT * bs) / 2
            
            self.game.canvas.create_text(
                ox, oy, 
                text="GAME OVER", 
                font=("Helvetica", self.game.block_size),
                fill="red",
                tag="game_over_text" # This tag is used for deletion 
            )


    def animation_loop(self):
        if self.paused or self.game.state != 'ELIMINATING':
            self._animation_loop_after_id = None
            return

        if self.game.animation_step == 0:
            self.game.animation_step = 1 
            self._animation_loop_after_id = self.master.after(ANIMATION_PAUSE_MS, self.animation_loop)
            
        elif self.game.animation_step <= GRID_WIDTH: 
            self.draw_board()
            self.game.animation_step += 1
            self._animation_loop_after_id = self.master.after(ANIMATION_WIPE_MS, self.animation_loop)
            
        else: 
            self._animation_loop_after_id = None 
            self.game.finalize_line_clear()
            self.draw_board() 
            
            if self.game.state == 'ELIMINATING':
                self.animation_loop()
            else:
                self.game_loop()

    def game_loop(self):
        if self.game.game_over or self.paused:
            self._game_loop_after_id = None
            return

        if self.game.state == 'ELIMINATING':
            if self._game_loop_after_id:
                self.master.after_cancel(self._game_loop_after_id)
                self._game_loop_after_id = None
            self.animation_loop()
            return

        self.game.step()
        self.draw_board() 
        
        delay = max(200, INITIAL_DELAY_MS - self.game.level * 100) 
        self._game_loop_after_id = self.master.after(delay, self.game_loop)

if __name__ == '__main__':
    root = tk.Tk()
    style = ttk.Style()
    style.theme_use('default')
    
    app = TetrisApp(root)
    root.mainloop()
