// Classic worker because the MediaPipe WASM loader uses importScripts.
self.exports = {};
importScripts('vision_bundle.js');
const {FilesetResolver, HandLandmarker} = self.exports;
delete self.exports;

async function start() {
  const files = await FilesetResolver.forVisionTasks('/tracker/wasm');
  const tracker = await HandLandmarker.createFromOptions(files, {
    baseOptions: {modelAssetPath: '/webcam-hand.task'},
    runningMode: 'VIDEO',
    numHands: 2,
    canvas: new OffscreenCanvas(1, 1)
  });
  self.onmessage = ({data: {frame, timestamp}}) => {
    try {
      const result = tracker.detectForVideo(frame, timestamp);
      const hands = result.landmarks.map(hand => hand.map(point => [point.x, point.y]));
      self.postMessage({hands});
    } catch (error) {
      self.postMessage({error: error.message});
    } finally {
      frame.close();
    }
  };
  self.postMessage({ready: true});
}

start().catch(error => self.postMessage({error: error.message}));
