import fastf1
import arcade
import arcade.gui as gui
import numpy as np


# Loading session
session = fastf1.get_session(2024,'Monza','R')
session.load()

# Getting circuit info to get rotation
circuit_info = session.get_circuit_info()

# getting the fastest lap of qualifying
drivers = session.drivers

fastest = session.laps.pick_fastest()
pos = fastest.get_telemetry()                                         #type:ignore
car_data = fastest.get_telemetry()                                     #type:ignore

# Getting the timestamps of all the points recorded
timestamps = pos['Time'].dt.total_seconds().to_numpy()                #type:ignore
speed = car_data.loc[:,('Speed','Time')]                              #type:ignore
speed['Time'] = speed.loc[:,'Time'].dt.total_seconds()
speed = speed.to_numpy()                                                      #type:ignore

# Rotating the points from origin based on track rotation
def rotate(xy,angle):
  R = np.array([
        [np.cos(angle), np.sin(angle)],
        [-np.sin(angle),np.cos(angle)]])
  return xy @ R.T

driver = fastest['Driver']                                            #type:ignore
driver_number = fastest['DriverNumber']                               #type:ignore
raw_xy = pos.loc[:,('X','Y')].to_numpy()                              #type:ignore
raw_speeds = car_data.loc[:,('Speed','Time')]                         #type:ignore
rotation_angle = circuit_info.rotation * np.pi/180                    #type:ignore
rot_xy = rotate(raw_xy,rotation_angle)

# Normalize the coordinates of tracks to draw the track
def normalize(points,speeds, target_size = 700):
  point = points.copy()
  speed = speeds.copy()
  
  min_x, max_x = point[:,0].min(),point[:,0].max()
  min_y,max_y = point[:,1].min(),point[:,1].max()
  
  point[:,0] -= (min_x + max_x)/2 
  point[:,1] -= (min_y + max_y)/2
  
  scale = target_size / max(max_x - min_x, max_y - min_y)
  speed[:,0] *= (5/18)
  speed[:,0] *= scale
  
  point *= scale
  
  return point,speed,scale


norm_xy,norm_speeds,scale = normalize(rot_xy,speed,700)

# Defining Window dimensions
WINDOW_W = 1500
WINDOW_H = 800
FPS = 60

# F1 Style Constants
HUD_BG_COLOR = (0, 0, 0, 200)      # Semi-transparent Black
HUD_BORDER_COLOR = (255, 24, 1)    # F1 Red
HUD_TEXT_COLOR = (255, 255, 255)   # White

def interpolate_to_master_timeline(car_path,timestamps):
  last_pos_index = 0 
  last_time = 0
  last_pos = car_path[0]
  last_rough_speeds_index = 0
  last_speed = 0
  smooth_speeds_array = []
  smooth_pos_array = []
  
  for i in range(1,len(car_path)):
    
    curr_pos = car_path[i]
    curr_time = timestamps[i]
    
    rough_speeds_arr = [x[0] for x in norm_speeds[last_rough_speeds_index:] if x[1]<=curr_time]
    
    num_points = round((timestamps[i] - last_time) * FPS)
      
    if rough_speeds_arr!= [] and num_points!=0:
      curr_speed = rough_speeds_arr[-1]
      acc = (curr_speed - last_speed)/num_points
      
      to_add = []
      x = last_speed          
      for j in range(int(num_points)):
        to_add.append(x)
        x += acc
      last_speed = curr_speed
      last_time = curr_time
      
      smooth_speeds_array.extend(to_add)
      last_speed = rough_speeds_arr[-1]
      last_rough_speeds_index += len(rough_speeds_arr)
    else:
      to_add = []
      for j in range(int(num_points)):
        to_add.append(last_speed)
      smooth_speeds_array.extend(to_add)
        
    mag = np.sqrt((curr_pos[0] - last_pos[0])**2 + (curr_pos[1] - last_pos[1])**2)
    dir_x = (curr_pos[0] - last_pos[0])/mag
    dir_y = (curr_pos[1] - last_pos[1])/mag
    
    
    for j in range(int(num_points)):
      speed = smooth_speeds_array[last_pos_index]
      movement = speed / FPS
      new_x = last_pos[0] + (dir_x * movement)
      new_y = last_pos[1] + (dir_y * movement)
      new_pos = tuple((new_x,new_y))
      smooth_pos_array.append(new_pos)
      last_pos = new_pos
      last_pos_index += 1
    last_pos = curr_pos
    last_time = timestamps[i]
  
  return smooth_pos_array,smooth_speeds_array


class F1Car(arcade.Window):
  def __init__(self,driver_name,car_path,timestamps):
    self.name = driver_name
    self.hud_toggle = False
    self.car_path = car_path
    self.timestamps = timestamps
    self.smooth_pos_array,self.smooth_speeds_array = interpolate_to_master_timeline(self.car_path,self.timestamps)
    self.x=0
    self.y=0
    self.speed = 0
    self.car_index = 0
  
  def update(self,current_time):
    self.current_time = current_time
    target_index = int(self.current_time * FPS)
    
    if target_index < len(self.smooth_pos_array):
        self.car_index = target_index
    else:
        self.car_index = len(self.smooth_pos_array) - 1
  
  def draw_car(self):
    self.x, self.y = self.smooth_pos_array[self.car_index]
    arcade.draw_circle_filled(self.x, self.y, 6, HUD_BORDER_COLOR)
    arcade.draw_circle_filled(self.x, self.y, 3, arcade.color.WHITE)
    
    # Calculate Speed
    self.speed = ((self.smooth_speeds_array[self.car_index])/scale) * (18/5)

    # --- IMPROVED HUD RENDERING (Arcade 3.0 Compatible) ---
    if self.hud_toggle:
        # 1. Configuration
        box_width = 140
        box_height = 55
        offset_x = 40
        offset_y = 40
        
        # 2. Calculate coordinates
        # We need Left and Bottom for the Rect, not Center
        box_left = self.x + offset_x
        box_bottom = self.y + offset_y
        
        # Create the Rect object (requires: left, bottom, width, height)
        # We access this via arcade.types.Rect
        hud_rect = arcade.LBWH(box_left, box_bottom, box_width, box_height)
        
        # Calculate center for the connecting line target
        box_center_x = box_left + (box_width / 2)
        box_center_y = box_bottom + (box_height / 2)
        
        # 3. Draw the "Callout" Line
        # Note: Arcade 3.0 draw_line takes tuples: (start_x, start_y), (end_x, end_y)
        arcade.draw_line(
            start_x= self.x, 
            start_y= self.y, 
            end_x= box_center_x - (box_width/2), 
            end_y= box_center_y - (box_height/2), 
            color=HUD_BORDER_COLOR, 
            line_width=2
        )

        # 4. Draw Background Box using the Rect object
        arcade.draw_rect_filled(hud_rect, HUD_BG_COLOR)
        
        # 5. Draw Border using the same Rect object
        arcade.draw_rect_outline(hud_rect, HUD_BORDER_COLOR, 2)
        
        # 6. Draw Text (Positions are relative to the box_left/box_bottom)
        driver_name_text = arcade.Text(
            f"{driver}",
            box_left + 10,
            box_bottom + 30, # Shifted up inside the box
            HUD_TEXT_COLOR,
            font_size=10,
            anchor_x="left",
            bold=True
        )
        driver_name_text.draw()
        
        speed_text = arcade.Text(
            f"{int(self.speed)} KM/H",
            box_left + 10,
            box_bottom + 10, # Shifted down inside the box
            HUD_TEXT_COLOR,
            font_size=18,
            anchor_x="left",
            font_name=("Consolas", "Courier New", "Arial"), 
            bold=True
        )
        speed_text.draw()
    
    
    
class TrackWindow(arcade.Window):
  def __init__(self):
    super().__init__(WINDOW_W,WINDOW_H,"Monza 2024 Qualifying Fastest lap")
    arcade.set_background_color((21, 21, 30))
    self.ui = gui.UIManager()
    self.ui.enable()
    self.hud_toggle = False
    vbox = gui.UIBoxLayout()
    
    driver_button = gui.UIFlatButton(text=f"{driver_number} {driver}",
                                     width=100,
                                     style={
                                       "font_size": 18,
                                          "normal": {
                                                  "font_color": arcade.color.WHITE,
                                                  "bg_color": (0, 0, 0, 200), # Semi-transparent black
                                                  "border_color": (255, 24, 1), # F1 Red
                                                  "border_width": 2,
                                              },
                                              "hover": {
                                                  "bg_color": (255, 24, 1),
                                                  "font_color": arcade.color.WHITE,
                                              },

                                            # Pressed state
                                            "press": {
                                                "bg_color": arcade.color.DARK_VIOLET,
                                                "font_color": arcade.color.WHITE
                                            }
                                        })
    
    @driver_button.event("on_click")
    def toggle(event):
      print(event)
      self.toggle_hud(event)
      
    vbox.add(driver_button.with_padding(all=5))
    anchor_layout = gui.UIAnchorLayout()
    
    anchor_layout.add(
      child = vbox,
      anchor_x = "left",
      anchor_y = "top",
    )
    self.ui.add(
      anchor_layout
    )
    self.centered_xy = norm_xy.copy()
    self.centered_xy[:,0] += WINDOW_W/2
    self.centered_xy[:,1] += WINDOW_H/2
    
    self.track_points = [tuple(p) for p in self.centered_xy]
    self.car_path = self.track_points
    
    self.timestamps = timestamps
    self.lap_time = self.timestamps[-1]
    
    self.current_time = 0.0
    self.car_index = 0
    
    self.playback_speed = 1.0
    
    self.smooth_pos_array , self.smooth_speeds_array = interpolate_to_master_timeline(self.car_path,self.timestamps)
    self.x=0
    self.y=0
    self.speed = 0
    self.mouse_x=0
    self.mouse_y =0
  
    self.hud = arcade.Text(f"Driver: {driver}   Speed: {self.speed:.2f} km/h",x=0,y=0,color=arcade.color.BLACK,font_size=15,width=150,multiline=True)
  
  def toggle_hud(self,event):
    self.hud_toggle = not self.hud_toggle
  
  def on_mouse_motion(self, x: int, y: int, dx: int, dy: int):
    self.mouse_x = x
    self.mouse_y = y
    
  def on_update(self, dt):
    self.current_time += dt * self.playback_speed
    
    # Calculate which index we should be at based on elapsed time
    target_index = int(self.current_time * FPS)
    
    if target_index < len(self.smooth_pos_array):
        self.car_index = target_index
    else:
        self.car_index = len(self.smooth_pos_array) - 1
    
  def on_draw(self):
        self.clear()
        self.ui.draw()
        
        # Draw Track
        arcade.draw_line_strip(
            self.track_points,
            color=(150, 150, 150),
            line_width=2,
        )
        
        # Update Car Position
        self.x, self.y = self.smooth_pos_array[self.car_index]
        
        # Draw Car
        arcade.draw_circle_filled(self.x, self.y, 6, HUD_BORDER_COLOR)
        arcade.draw_circle_filled(self.x, self.y, 3, arcade.color.WHITE)
        
        # Calculate Speed
        self.speed = ((self.smooth_speeds_array[self.car_index])/scale) * (18/5)

        # --- IMPROVED HUD RENDERING (Arcade 3.0 Compatible) ---
        if self.hud_toggle:
            # 1. Configuration
            box_width = 140
            box_height = 55
            offset_x = 40
            offset_y = 40
            
            # 2. Calculate coordinates
            # We need Left and Bottom for the Rect, not Center
            box_left = self.x + offset_x
            box_bottom = self.y + offset_y
            
            # Create the Rect object (requires: left, bottom, width, height)
            # We access this via arcade.types.Rect
            hud_rect = arcade.LBWH(box_left, box_bottom, box_width, box_height)
            
            # Calculate center for the connecting line target
            box_center_x = box_left + (box_width / 2)
            box_center_y = box_bottom + (box_height / 2)
            
            # 3. Draw the "Callout" Line
            # Note: Arcade 3.0 draw_line takes tuples: (start_x, start_y), (end_x, end_y)
            arcade.draw_line(
                start_x= self.x, 
                start_y= self.y, 
                end_x= box_center_x - (box_width/2), 
                end_y= box_center_y - (box_height/2), 
                color=HUD_BORDER_COLOR, 
                line_width=2
            )

            # 4. Draw Background Box using the Rect object
            arcade.draw_rect_filled(hud_rect, HUD_BG_COLOR)
            
            # 5. Draw Border using the same Rect object
            arcade.draw_rect_outline(hud_rect, HUD_BORDER_COLOR, 2)
            
            # 6. Draw Text (Positions are relative to the box_left/box_bottom)
            driver_name_text = arcade.Text(
                f"{driver}",
                box_left + 10,
                box_bottom + 30, # Shifted up inside the box
                HUD_TEXT_COLOR,
                font_size=10,
                anchor_x="left",
                bold=True
            )
            driver_name_text.draw()
            
            speed_text = arcade.Text(
                f"{int(self.speed)} KM/H",
                box_left + 10,
                box_bottom + 10, # Shifted down inside the box
                HUD_TEXT_COLOR,
                font_size=18,
                anchor_x="left",
                font_name=("Consolas", "Courier New", "Arial"), 
                bold=True
            )
            speed_text.draw()
            
    
TrackWindow()
arcade.run()
  