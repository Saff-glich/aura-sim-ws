# Parking-box detection result.
# Corner coordinates are expressed in the ROBOT base frame
# (base_link): +X forward, +Y left.
#
# The 4 keys walk the box perimeter in this exact order:
#   tr = top-right, tl = top-left, bl = bottom-left, br = bottom-right

std_msgs/Header header

# --- Box center + orientation -----------------------------------------
float64 x             # box center X in base_link (m)
float64 y             # box center Y in base_link (m)
float64 theta         # box long-axis heading in base_link (rad)
float64 width         # short side (m)
float64 length        # long side (m)

# --- Metadata --------------------------------------------------------
int32   parking_type  # 0 = reverse / perpendicular, 1 = parallel
bool    valid         # whether dims matched the expected box
int32   num_corners_detected  # how many of the 4 corners were truly observed

# --- Individual corners (each has a *_detected flag) ------------------
bool  tr_detected
float64 tr_x
float64 tr_y

bool  tl_detected
float64 tl_x
float64 tl_y

bool  bl_detected
float64 bl_x
float64 bl_y

bool  br_detected
float64 br_x
float64 br_y
