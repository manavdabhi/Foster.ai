package ai.foster.app

import android.content.res.AssetManager
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

/**
 * Exact Kotlin port of `code/webcam.py` (hand_features, word_features, predict, classify).
 */
class WebcamClassifier(
    val labels: List<String>,
    private val mean: DoubleArray,
    private val scale: DoubleArray,
    private val weights: Array<Array<DoubleArray>>,
    private val biases: Array<DoubleArray>
) {

    data class Result(val label: String?, val confidence: Double)

    fun predict(features: DoubleArray): DoubleArray {
        var x = DoubleArray(features.size) { i -> (features[i] - mean[i]) / scale[i] }
        for (layer in 0 until 3) {
            val w = weights[layer]
            val b = biases[layer]
            val out = DoubleArray(b.size)
            for (j in b.indices) {
                var sum = b[j]
                for (i in x.indices) {
                    sum += x[i] * w[i][j]
                }
                out[j] = if (layer < 2) max(sum, 0.0) else sum
            }
            x = out
        }
        var maxVal = Double.NEGATIVE_INFINITY
        for (v in x) if (v > maxVal) maxVal = v
        var sumExp = 0.0
        val probs = DoubleArray(x.size) { i ->
            val e = exp(x[i] - maxVal)
            sumExp += e
            e
        }
        for (i in probs.indices) probs[i] /= sumExp
        return probs
    }

    fun classifyLetters(hand: Array<DoubleArray>): Result {
        val probs = predict(handFeatures(hand))
        return topResult(probs, 0.95)
    }

    fun classifyWords(sequence: Array<Array<Array<DoubleArray>>>): Result {
        val probs = predict(wordFeatures(sequence))
        return topResult(probs, 0.85)
    }

    private fun topResult(probs: DoubleArray, threshold: Double): Result {
        var best = 0
        for (i in 1 until probs.size) {
            if (probs[i] > probs[best]) best = i
        }
        val confidence = probs[best]
        val label = if (confidence >= threshold) labels[best] else null
        return Result(label, confidence)
    }

    companion object {
        private val SCALE_JOINTS = intArrayOf(5, 9, 13, 17)
        private val TIP_JOINTS = intArrayOf(4, 8, 12, 16, 20)

        fun load(assets: AssetManager, path: String): WebcamClassifier {
            val json = JSONObject(assets.open(path).bufferedReader().use { it.readText() })
            val labelsArr = json.getJSONArray("labels")
            val labels = List(labelsArr.length()) { labelsArr.getString(it) }
            val mean = readDoubleArray(json.getJSONArray("mean"))
            val scale = readDoubleArray(json.getJSONArray("scale"))
            val weights = arrayOf(
                readMatrix(json.getJSONArray("w0")),
                readMatrix(json.getJSONArray("w1")),
                readMatrix(json.getJSONArray("w2"))
            )
            val biases = arrayOf(
                readDoubleArray(json.getJSONArray("b0")),
                readDoubleArray(json.getJSONArray("b1")),
                readDoubleArray(json.getJSONArray("b2"))
            )
            return WebcamClassifier(labels, mean, scale, weights, biases)
        }

        private fun readDoubleArray(arr: JSONArray): DoubleArray =
            DoubleArray(arr.length()) { arr.getDouble(it) }

        private fun readMatrix(arr: JSONArray): Array<DoubleArray> =
            Array(arr.length()) { i -> readDoubleArray(arr.getJSONArray(i)) }

        /**
         * Matches Python `hand_features(points)` where `points` is shape (21, 3).
         * Returns 168 features: 63 relative coords + 105 tip-to-landmark distances.
         */
        fun handFeatures(points: Array<DoubleArray>): DoubleArray {
            val wx = points[0][0]
            val wy = points[0][1]
            val wz = points[0][2]
            val p = Array(21) { i ->
                doubleArrayOf(points[i][0] - wx, points[i][1] - wy, points[i][2] - wz)
            }
            var scaleSum = 0.0
            for (idx in SCALE_JOINTS) {
                scaleSum += norm3(p[idx][0], p[idx][1], p[idx][2])
            }
            val handScale = max(scaleSum / 4.0, 1e-6)
            for (i in 0 until 21) {
                p[i][0] /= handScale
                p[i][1] /= handScale
                p[i][2] /= handScale
            }
            val out = DoubleArray(168)
            var pos = 0
            for (i in 0 until 21) {
                out[pos++] = p[i][0]
                out[pos++] = p[i][1]
                out[pos++] = p[i][2]
            }
            for (tipIdx in TIP_JOINTS) {
                val tx = p[tipIdx][0]
                val ty = p[tipIdx][1]
                val tz = p[tipIdx][2]
                for (j in 0 until 21) {
                    out[pos++] = norm3(tx - p[j][0], ty - p[j][1], tz - p[j][2])
                }
            }
            return out
        }

        /**
         * Matches Python `word_features(sequence)` where `sequence` is shape (T, 2, 21, 3).
         * Pools hand shapes, movement and two-hand spacing over temporal thirds + std.
         * Returns 172 features.
         */
        fun wordFeatures(sequence: Array<Array<Array<DoubleArray>>>): DoubleArray {
            val tLen = sequence.size
            val sizes = Array(tLen) { DoubleArray(2) }
            val valid = Array(tLen) { BooleanArray(2) }
            val validList = mutableListOf<Double>()
            var validCount0 = 0
            var validCount1 = 0

            for (t in 0 until tLen) {
                for (s in 0..1) {
                    val dx = sequence[t][s][9][0] - sequence[t][s][0][0]
                    val dy = sequence[t][s][9][1] - sequence[t][s][0][1]
                    val sz = hypot(dx, dy)
                    sizes[t][s] = sz
                    val v = sz > 1e-5
                    valid[t][s] = v
                    if (v) {
                        validList.add(sz)
                        if (s == 0) validCount0++ else validCount1++
                    }
                }
            }
            val side = if (validCount0 >= validCount1) 0 else 1
            val scale = max(median(validList), 1e-5)

            // Dominant hand wrist mean for relative motion
            var meanWx = 0.0
            var meanWy = 0.0
            val primarySide = IntArray(tLen)
            for (t in 0 until tLen) {
                val ps = if (valid[t][side]) side else 1 - side
                primarySide[t] = ps
                meanWx += sequence[t][ps][0][0]
                meanWy += sequence[t][ps][0][1]
            }
            meanWx /= tLen
            meanWy /= tLen

            // Per-frame features: shape(primary)=19 + shape(secondary)=19 + motion=2 + spacing=2 + both=1 = 43
            val featDim = 43
            val features = Array(tLen) { DoubleArray(featDim) }
            for (t in 0 until tLen) {
                val ps = primarySide[t]
                val ss = 1 - ps
                val both = valid[t][0] && valid[t][1]
                var col = 0

                col = writeShape(features[t], col, sequence[t][ps], scale, true)
                col = writeShape(features[t], col, sequence[t][ss], scale, both)

                // motion (x, y)
                features[t][col++] = (sequence[t][ps][0][0] - meanWx) / scale
                features[t][col++] = (sequence[t][ps][0][1] - meanWy) / scale

                // spacing (|dx|, |dy|), zeroed if not both hands visible
                if (both) {
                    features[t][col++] = abs(sequence[t][0][0][0] - sequence[t][1][0][0]) / scale
                    features[t][col++] = abs(sequence[t][0][0][1] - sequence[t][1][0][1]) / scale
                } else {
                    features[t][col++] = 0.0
                    features[t][col++] = 0.0
                }

                // both indicator
                features[t][col++] = if (both) 1.0 else 0.0

                // np.clip(features, -4, 4)
                for (c in 0 until featDim) {
                    features[t][c] = min(4.0, max(-4.0, features[t][c]))
                }
            }

            // np.array_split(features, 3): first (tLen % 3) segments get (tLen / 3 + 1) rows
            val baseSize = tLen / 3
            val rem = tLen % 3
            val out = DoubleArray(featDim * 4)
            var start = 0
            for (seg in 0 until 3) {
                val len = baseSize + if (seg < rem) 1 else 0
                val end = start + len
                val offset = seg * featDim
                for (c in 0 until featDim) {
                    var sum = 0.0
                    for (t in start until end) sum += features[t][c]
                    out[offset + c] = sum / len
                }
                start = end
            }

            // std(0) with ddof=0 (numpy default)
            val stdOffset = 3 * featDim
            for (c in 0 until featDim) {
                var sum = 0.0
                for (t in 0 until tLen) sum += features[t][c]
                val m = sum / tLen
                var varSum = 0.0
                for (t in 0 until tLen) {
                    val d = features[t][c] - m
                    varSum += d * d
                }
                out[stdOffset + c] = sqrt(varSum / tLen)
            }
            return out
        }

        private fun writeShape(
            dest: DoubleArray,
            startCol: Int,
            hand: Array<DoubleArray>,
            scale: Double,
            active: Boolean
        ): Int {
            var col = startCol
            if (!active) {
                for (i in 0 until 19) dest[col++] = 0.0
                return col
            }
            val wx = hand[0][0]
            val wy = hand[0][1]
            val tipX = DoubleArray(5)
            val tipY = DoubleArray(5)
            for (i in 0 until 5) {
                val idx = 4 + i * 4
                tipX[i] = (hand[idx][0] - wx) / scale
                tipY[i] = (hand[idx][1] - wy) / scale
                dest[col++] = tipX[i]
                dest[col++] = tipY[i]
            }
            for (i in 0 until 5) {
                dest[col++] = hypot(tipX[i], tipY[i])
            }
            for (i in 1 until 5) {
                dest[col++] = hypot(tipX[i] - tipX[0], tipY[i] - tipY[0])
            }
            return col
        }

        private fun norm3(x: Double, y: Double, z: Double): Double = sqrt(x * x + y * y + z * z)

        private fun hypot(x: Double, y: Double): Double = sqrt(x * x + y * y)

        private fun median(values: List<Double>): Double {
            if (values.isEmpty()) return 0.0
            val sorted = values.sorted()
            val mid = sorted.size / 2
            return if (sorted.size % 2 == 1) sorted[mid] else (sorted[mid - 1] + sorted[mid]) / 2.0
        }
    }
}
