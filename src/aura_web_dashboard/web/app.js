const CFG = window.NXGV_CONFIG;
const host = window.location.hostname;
const rosbridgeURL = `ws://${host}:${CFG.ROSBRIDGE_PORT}`;
const cameraStreamURL = `http://${host}:${CFG.WEB_VIDEO_PORT}/stream?topic=${CFG.CAMERA_TOPIC}&type=mjpeg&quality=75`;
const get = (id) => document.getElementById(id);
const ros = new ROSLIB.Ros();

function topic(name, messageType, throttle_rate = 0) {
  return new ROSLIB.Topic({ ros, name, messageType, throttle_rate, queue_length: 1 });
}

const cmdVelTopic = topic(CFG.CMD_VEL_TOPIC, 'geometry_msgs/msg/Twist');
const odomTopic = topic(CFG.ODOM_TOPIC, 'nav_msgs/msg/Odometry', 150);
const scanTopic = topic(CFG.SCAN_TOPIC, 'sensor_msgs/msg/LaserScan', 200);
const imuTopic = topic(CFG.IMU_TOPIC, 'sensor_msgs/msg/Imu', 150);
const detectionsTopic = topic(CFG.DETECTIONS_TOPIC, 'aura_msgs/msg/DetectionArray', 200);
const debugTopic = topic(CFG.YOLO_IMAGE_TOPIC, 'sensor_msgs/msg/CompressedImage', 160);

let reconnectTimer = null;
let lastDetection = 0;
let lastScan = 0;
let yoloView = false;

function setConnection(online) {
  const badge = get('connection-status');
  badge.textContent = online ? 'Link online' : 'Link offline';
  badge.className = `pill ${online ? 'pill-on-connect' : 'pill-off'}`;
}

function showCamera(useYolo) {
  if (yoloView === useYolo && get('camera-stream').hasAttribute('src')) return;
  const wasShowingYolo = yoloView;
  yoloView = useYolo;
  const image = get('camera-stream');
  get('camera-label').textContent = useYolo ? 'Kamera dengan pengesanan YOLO' : 'Kamera AURA';
  for (const id of ['camera-raw', 'camera-yolo']) {
    const selected = (id === 'camera-yolo') === useYolo;
    get(id).classList.toggle('is-active', selected);
    get(id).setAttribute('aria-pressed', String(selected));
  }
  if (useYolo) {
    image.removeAttribute('src');
    debugTopic.subscribe(showYoloFrame);
  } else {
    if (wasShowingYolo) debugTopic.unsubscribe(showYoloFrame);
    image.src = cameraStreamURL;
  }
}

function showYoloFrame(message) {
  if (yoloView) get('camera-stream').src = `data:image/jpeg;base64,${message.data}`;
}

get('camera-raw').addEventListener('click', () => showCamera(false));
get('camera-yolo').addEventListener('click', () => showCamera(true));
get('camera-stream').addEventListener('error', () => {
  setTimeout(() => {
    if (!yoloView) get('camera-stream').src = cameraStreamURL;
  }, 1500);
});

detectionsTopic.subscribe((msg) => {
  lastDetection = Date.now();
  get('camera-yolo').disabled = false;
  const detections = msg.detections || [];
  const found = detections.slice(0, 4).map((item) =>
    `${item.class_name} ${Math.round(item.confidence * 100)}%`).join(' · ');
  get('yolo-status').textContent = found || 'YOLO aktif · Tiada pengesanan pada imej ini';
});

odomTopic.subscribe(({ twist: { twist } }) => {
  get('val-lin-x').innerHTML = `${twist.linear.x.toFixed(2)}<small> m/s</small>`;
  get('val-ang-z').innerHTML = `${twist.angular.z.toFixed(2)}<small> rad/s</small>`;
});

let smoothRoll = 0.0, smoothPitch = 0.0, smoothYaw = 0.0;
const IMU_DISPLAY_SMOOTHING = 0.15;

imuTopic.subscribe((msg) => {
  const q = msg.orientation;
  const rawRoll = Math.atan2(2 * (q.w * q.x + q.y * q.z), 1 - 2 * (q.x * q.x + q.y * q.y)) * (180 / Math.PI);
  const sinp = 2 * (q.w * q.y - q.z * q.x);
  const rawPitch = Math.abs(sinp) >= 1 ? Math.sign(sinp) * 90 : Math.asin(sinp) * (180 / Math.PI);
  const rawYaw = Math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)) * (180 / Math.PI);

  smoothRoll += IMU_DISPLAY_SMOOTHING * (rawRoll - smoothRoll);
  smoothPitch += IMU_DISPLAY_SMOOTHING * (rawPitch - smoothPitch);
  smoothYaw += IMU_DISPLAY_SMOOTHING * (rawYaw - smoothYaw);

  get('val-imu-roll').innerText = `${smoothRoll.toFixed(1)}°`;
  get('val-imu-pitch').innerText = `${smoothPitch.toFixed(1)}°`;
  get('val-imu-yaw').innerText = `${smoothYaw.toFixed(1)}°`;
});

const lidarCanvas = document.getElementById('lidar-canvas');
const lidarCtx = lidarCanvas.getContext('2d');
const lidarCenter = lidarCanvas.width / 2;
function drawLidar(msg) {
  lidarCtx.fillStyle = '#0a0a10';
  lidarCtx.fillRect(0, 0, lidarCanvas.width, lidarCanvas.height);
  lidarCtx.strokeStyle = 'rgba(148, 151, 166, 0.2)';
  lidarCtx.beginPath();
  lidarCtx.moveTo(lidarCenter, 0); lidarCtx.lineTo(lidarCenter, lidarCanvas.height);
  lidarCtx.moveTo(0, lidarCenter); lidarCtx.lineTo(lidarCanvas.width, lidarCenter);
  lidarCtx.stroke();
  lidarCtx.fillStyle = '#f472b6';
  lidarCtx.beginPath(); lidarCtx.arc(lidarCenter, lidarCenter, 3, 0, 2 * Math.PI); lidarCtx.fill();
  lidarCtx.fillStyle = '#8b5cf6';
  // Lukis setiap titik ke-2 sahaja -- separuh kerja CPU, radar tetap nampak sama je
  // pada resolusi canvas 180x180 (mata manusia tak nampak beza).
  const step = 2;
  for (let i = 0; i < msg.ranges.length; i += step) {
    const r = msg.ranges[i];
    if (r > msg.range_min && r < msg.range_max) {
      const a = msg.angle_min + i * msg.angle_increment;
      const x = lidarCenter - (r * Math.sin(a) * 22);
      const y = lidarCenter - (r * Math.cos(a) * 22);
      lidarCtx.fillRect(x, y, 2, 2);
    }
  }
}


function updateScan(msg) {
  lastScan = Date.now();
  drawLidar(msg);
}

scanTopic.subscribe(updateScan);
document.querySelectorAll('.chip[data-target]').forEach((button) => {
  button.addEventListener('click', () => {
    const panel = get(button.dataset.target);
    const hidden = panel.classList.toggle('is-hidden');
    button.classList.toggle('is-active', !hidden);
    if (panel.id === 'panel-lidar') {
      if (hidden) scanTopic.unsubscribe(updateScan);
      else scanTopic.subscribe(updateScan);
    }
    if (panel.id === 'joystick-block' && hidden) stopDrive();
  });
});

setInterval(() => {
  get('scan-status').textContent = Date.now() - lastScan < 3000 ? '· Aktif' : '· Menunggu';
  if (Date.now() - lastDetection >= 3000) {
    get('camera-yolo').disabled = true;
    get('yolo-status').textContent = 'Menunggu node YOLO';
    if (yoloView) showCamera(false);
  }
}, 500);

const joyBase = get('custom-joystick-base');
const joyStick = get('custom-joystick-stick');
let targetLinX = 0;
let targetAngZ = 0;
let currentLinX = 0;
let currentAngZ = 0;
let driveTimer = null;
let activePointer = null;
let MAX_LIN_VEL = CFG.MAX_LINEAR_SPEED;
const MAX_ANG_VEL = CFG.MAX_ANGULAR_RATE;
const JOY_MAX_RADIUS = 55; // separuh lebar #custom-joystick-base (110px)

const STEERING_EXPO = 1.6;
let ANG_SLEW_RATE = 0.9;   // rad/s -- default lebih gentle drpd sebelum ni (1.8 -> 0.9)
const LIN_SLEW_RATE = 0.8; // m/s
const TICK_HZ = CFG.PUBLISH_RATE_HZ || 20;
const TICK_DT = 1.0 / TICK_HZ;

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

const SPEED_STEP = 0.04;
const SPEED_MIN = 0.1;
const SPEED_MAX = CFG.MAX_LINEAR_SPEED;
let stagedMaxSpeed = null;
const valMaxSpeedEl = get('val-max-speed');

function refreshMaxSpeedDisplay() {
  const shown = stagedMaxSpeed !== null ? stagedMaxSpeed : MAX_LIN_VEL;
  valMaxSpeedEl.innerText = shown.toFixed(2);
}
get('btn-speed-down').addEventListener('click', () => {
  const base = stagedMaxSpeed !== null ? stagedMaxSpeed : MAX_LIN_VEL;
  stagedMaxSpeed = Math.max(SPEED_MIN, +(base - SPEED_STEP).toFixed(2));
  refreshMaxSpeedDisplay();
});
get('btn-speed-up').addEventListener('click', () => {
  const base = stagedMaxSpeed !== null ? stagedMaxSpeed : MAX_LIN_VEL;
  stagedMaxSpeed = Math.min(SPEED_MAX, +(base + SPEED_STEP).toFixed(2));
  refreshMaxSpeedDisplay();
});
get('btn-speed-set').addEventListener('click', () => {
  if (stagedMaxSpeed === null) return;
  MAX_LIN_VEL = stagedMaxSpeed;
  stagedMaxSpeed = null;
  refreshMaxSpeedDisplay();
});
refreshMaxSpeedDisplay();

const SMOOTH_STEP = 0.2;
const SMOOTH_MIN = 0.3;
const SMOOTH_MAX = 3.0;
let stagedSmoothness = null;
const valSmoothEl = get('val-smoothness');

function refreshSmoothDisplay() {
  const shown = stagedSmoothness !== null ? stagedSmoothness : ANG_SLEW_RATE;
  valSmoothEl.innerText = shown.toFixed(1);
}
get('btn-smooth-down').addEventListener('click', () => {
  const base = stagedSmoothness !== null ? stagedSmoothness : ANG_SLEW_RATE;
  stagedSmoothness = Math.max(SMOOTH_MIN, +(base - SMOOTH_STEP).toFixed(1));
  refreshSmoothDisplay();
});
get('btn-smooth-up').addEventListener('click', () => {
  const base = stagedSmoothness !== null ? stagedSmoothness : ANG_SLEW_RATE;
  stagedSmoothness = Math.min(SMOOTH_MAX, +(base + SMOOTH_STEP).toFixed(1));
  refreshSmoothDisplay();
});
get('btn-smooth-set').addEventListener('click', () => {
  if (stagedSmoothness === null) return;
  ANG_SLEW_RATE = stagedSmoothness;
  stagedSmoothness = null;
  refreshSmoothDisplay();
});
refreshSmoothDisplay();


function publishDrive() {
  if (!ros.isConnected) return;
  cmdVelTopic.publish(new ROSLIB.Message({
    linear: { x: currentLinX, y: 0, z: 0 },
    angular: { x: 0, y: 0, z: currentAngZ }
  }));
}

function updateJoystick(event) {
  const rect = joyBase.getBoundingClientRect();
  const dx = event.clientX - (rect.left + rect.width / 2);
  const dy = event.clientY - (rect.top + rect.height / 2);
  const scale = Math.max(1, Math.hypot(dx, dy) / JOY_MAX_RADIUS);
  const x = dx / scale;
  const y = dy / scale;
  joyStick.style.transform = `translate(${x}px, ${y}px)`;
  targetLinX = -y / JOY_MAX_RADIUS * MAX_LIN_VEL;
  targetAngZ = -Math.sign(x) * Math.pow(Math.abs(x) / JOY_MAX_RADIUS, STEERING_EXPO) * MAX_ANG_VEL;
}

function stopDrive() {
  if (activePointer === null) return;
  const pointer = activePointer;
  activePointer = null;
  clearInterval(driveTimer);
  targetLinX = targetAngZ = currentLinX = currentAngZ = 0;
  joyStick.style.transform = 'translate(0, 0)';
  if (joyBase.hasPointerCapture(pointer)) joyBase.releasePointerCapture(pointer);
  publishDrive();
}

joyBase.addEventListener('pointerdown', (event) => {
  if (activePointer !== null || event.button !== 0 || !ros.isConnected) return;
  event.preventDefault();
  activePointer = event.pointerId;
  joyBase.setPointerCapture(activePointer);
  updateJoystick(event);
  driveTimer = setInterval(() => {
    currentLinX += clamp(targetLinX - currentLinX, -LIN_SLEW_RATE * TICK_DT, LIN_SLEW_RATE * TICK_DT);
    currentAngZ += clamp(targetAngZ - currentAngZ, -ANG_SLEW_RATE * TICK_DT, ANG_SLEW_RATE * TICK_DT);
    publishDrive();
  }, 1000 / TICK_HZ);
});
joyBase.addEventListener('pointermove', (event) => {
  if (event.pointerId === activePointer) updateJoystick(event);
});
for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) {
  joyBase.addEventListener(event, (e) => {
    if (e.pointerId === activePointer) stopDrive();
  });
}
window.addEventListener('blur', stopDrive);
window.addEventListener('pagehide', stopDrive);
document.addEventListener('visibilitychange', () => {
  if (document.hidden) stopDrive();
});

ros.on('connection', () => {
  clearTimeout(reconnectTimer);
  reconnectTimer = null;
  setConnection(true);
});
ros.on('error', () => setConnection(false));
ros.on('close', () => {
  setConnection(false);
  stopDrive();
  if (!reconnectTimer) {
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      ros.connect(rosbridgeURL);
    }, 1500);
  }
});
ros.connect(rosbridgeURL);
showCamera(false);
