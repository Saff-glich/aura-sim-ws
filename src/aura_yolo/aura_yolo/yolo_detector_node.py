from ast import literal_eval
from pathlib import Path
from time import monotonic

import cv2
import numpy as np
import rclpy
from ament_index_python.packages import get_package_share_directory
from aura_msgs.msg import Detection, DetectionArray
from cv_bridge import CvBridge, CvBridgeError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage, Image


class OnnxDetector:
    def __init__(self, model_path):
        try:
            import onnxruntime as ort
        except ImportError as error:
            raise RuntimeError('Pasang ONNX Runtime dengan bash setup_yolo.sh.') from error

        if model_path.suffix.lower() != '.onnx' or not model_path.is_file():
            raise ValueError(f'Pilih fail ONNX yang wujud: {model_path}')

        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(model_path), sess_options=options, providers=['CPUExecutionProvider'],
        )
        model_input = self.session.get_inputs()[0]
        self.input_name = model_input.name
        batch, channels, self.height, self.width = model_input.shape
        if (batch != 1 or channels != 3 or model_input.type != 'tensor(float)'
                or not isinstance(self.height, int) or not isinstance(self.width, int)):
            raise ValueError('Model perlu input RGB float32 bersaiz tetap [1, 3, tinggi, lebar].')

        metadata = self.session.get_modelmeta().custom_metadata_map
        labels = literal_eval(metadata.get('names', '{}'))
        self.labels = labels if isinstance(labels, dict) else dict(enumerate(labels))

    def detect(self, image, confidence, iou):
        # Letterbox preserves aspect ratio. Reverse the same padding for the output boxes.
        h, w = image.shape[:2]
        scale = min(self.width / w, self.height / h)
        size = (max(1, round(w * scale)), max(1, round(h * scale)))
        left, top = (self.width - size[0]) // 2, (self.height - size[1]) // 2
        padded = np.full((self.height, self.width, 3), 114, dtype=np.uint8)
        padded[top:top + size[1], left:left + size[0]] = cv2.resize(image, size)
        tensor = cv2.dnn.blobFromImage(padded, scalefactor=1 / 255.0, swapRB=True)
        output = self.session.run(None, {self.input_name: tensor})[0]
        if output.ndim != 3 or output.shape[1] < 5 or (self.labels and
                output.shape[1] != 4 + len(self.labels)):
            raise ValueError(f'Output YOLO detect tanpa NMS dijangka, diterima {output.shape}.')

        predictions = output[0].T
        scores = predictions[:, 4:].max(axis=1)
        selected = (scores > confidence) & np.isfinite(predictions).all(axis=1)
        candidates, scores = predictions[selected], scores[selected]
        classes = candidates[:, 4:].argmax(axis=1)
        centers, sizes = candidates[:, :2], candidates[:, 2:4]
        low = np.clip((centers - sizes / 2 - (left, top)) / scale, (0, 0), (w, h))
        high = np.clip((centers + sizes / 2 - (left, top)) / scale, (0, 0), (w, h))
        boxes = np.column_stack((low, high - low))
        valid = (boxes[:, 2] > 0) & (boxes[:, 3] > 0)

        for class_id in np.unique(classes[valid]):
            keep = valid & (classes == class_id)
            class_boxes, class_scores = boxes[keep], scores[keep]
            indices = cv2.dnn.NMSBoxes(
                class_boxes.tolist(), class_scores.tolist(), confidence, iou,
            )
            for index in np.asarray(indices).reshape(-1):
                yield class_id, class_scores[index], class_boxes[index]


class YoloDetectorNode(Node):
    def __init__(self):
        super().__init__('yolo_detector_node')
        share = Path(get_package_share_directory('aura_yolo'))
        model_path = Path(self.declare_parameter('model_path', str(share / 'models/best.onnx')).value)
        self.conf = self.declare_parameter('conf_threshold', 0.45).value
        self.iou = self.declare_parameter('iou_threshold', 0.45).value
        rate = self.declare_parameter('max_fps', 5.0).value
        if not (0 < self.conf < 1 and 0 < self.iou < 1 and 0 < rate <= 30):
            raise ValueError('Gunakan threshold antara 0 dan 1 dan max_fps antara 0 dan 30.')

        camera = self.declare_parameter('camera_topic', '/camera_sensor/image_raw').value
        detections = self.declare_parameter('detections_topic', '/perception/detections').value
        debug_image = self.declare_parameter(
            'debug_image_topic', '/perception/yolo_debug_image/compressed',
        ).value

        self.detector = OnnxDetector(model_path.expanduser())
        self.bridge = CvBridge()
        self.interval = 1 / rate
        self.next_frame = 0.0
        image_qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.det_pub = self.create_publisher(DetectionArray, detections, 10)
        self.debug_pub = self.create_publisher(CompressedImage, debug_image, image_qos)
        self.camera_sub = self.create_subscription(Image, camera, self.on_image, image_qos)
        self.get_logger().info(f'YOLO CPU sedia. {model_path.name}, {camera} → {detections}')

    def on_image(self, msg):
        now = monotonic()
        if now < self.next_frame:
            return
        self.next_frame = now + self.interval

        try:
            image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except CvBridgeError as error:
            self.get_logger().error(f'Gagal membaca imej kamera: {error}')
            return

        result = DetectionArray(header=msg.header)
        draw = self.debug_pub.get_subscription_count() > 0
        annotated = image.copy() if draw else None
        for class_id, score, box in self.detector.detect(image, self.conf, self.iou):
            x, y, width, height = box
            name = self.detector.labels.get(int(class_id), str(class_id))
            result.detections.append(Detection(
                class_name=name, class_id=int(class_id), confidence=float(score), track_id=-1,
                bbox_x=float(x), bbox_y=float(y), bbox_width=float(width), bbox_height=float(height),
                distance_valid=False,
            ))
            if draw:
                color = (50, 220, 90)
                cv2.rectangle(annotated, (int(x), int(y)), (int(x + width), int(y + height)), color, 2)
                cv2.putText(annotated, f'{name} {score:.0%}', (int(x), max(15, int(y) - 5)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

        self.det_pub.publish(result)
        if draw:
            ok, jpeg = cv2.imencode('.jpg', annotated, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if ok:
                self.debug_pub.publish(CompressedImage(
                    header=msg.header, format='jpeg', data=jpeg.tobytes(),
                ))


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = YoloDetectorNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()
