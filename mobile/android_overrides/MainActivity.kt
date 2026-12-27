package com.isens.gatedock

import android.annotation.SuppressLint
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodChannel

/**
 * Forwards barcode data from POS scan engines (broadcast / intent output mode) to Flutter.
 * Keyboard (wedge) output mode needs nothing here - the code is typed into the focused field.
 */
class MainActivity : FlutterActivity() {
    private var sink: EventChannel.EventSink? = null
    private var receiver: BroadcastReceiver? = null

    // action -> extra key used by common Android POS / handheld scanners
    private val actions = mutableListOf(
        "com.sunmi.scanner.ACTION_DATA_CODE_RECEIVED" to "data",
        "android.intent.ACTION_DECODE_DATA" to "barcode_string",
        "android.intent.action.SCANRESULT" to "value",
        "com.android.server.scannerservice.broadcast" to "scannerdata",
        "nlscan.action.SCANNER_RESULT" to "SCAN_BARCODE1",
        "com.symbol.datawedge.api.RESULT_ACTION" to "com.symbol.datawedge.data_string",
        "com.honeywell.decode.intent.action.EDIT_DATA" to "data",
        "scan.rcv.message" to "barocode",
        "com.ubx.datawedge.SCANNER_DECODE_EVENT" to "barcode_string",
        "com.scanner.broadcast" to "data"
    )
    private val fallbackKeys = listOf("data", "barcode_string", "value", "barcode", "scannerdata", "SCAN_BARCODE1",
        "decode_data", "barocode", "com.symbol.datawedge.data_string")

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        EventChannel(flutterEngine.dartExecutor.binaryMessenger, "gatedock/scanner").setStreamHandler(
            object : EventChannel.StreamHandler {
                override fun onListen(arguments: Any?, events: EventChannel.EventSink?) {
                    sink = events
                    register()
                }

                override fun onCancel(arguments: Any?) {
                    unregister()
                    sink = null
                }
            })
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "gatedock/scanner_config").setMethodCallHandler { call, result ->
            if (call.method == "setCustom") {
                val action = call.argument<String>("action")
                val extra = call.argument<String>("extra")
                if (!action.isNullOrBlank() && !extra.isNullOrBlank()) {
                    actions.removeAll { it.first == action }
                    actions.add(0, action to extra)
                    if (sink != null) register()
                }
                result.success(true)
            } else {
                result.notImplemented()
            }
        }
    }

    @SuppressLint("UnspecifiedRegisterReceiverFlag")
    private fun register() {
        unregister()
        val filter = IntentFilter()
        actions.forEach { filter.addAction(it.first) }
        val r = object : BroadcastReceiver() {
            override fun onReceive(context: Context?, intent: Intent?) {
                if (intent == null) return
                val key = actions.firstOrNull { it.first == intent.action }?.second
                var value: String? = null
                if (key != null) {
                    value = intent.getStringExtra(key) ?: intent.getByteArrayExtra(key)?.let { String(it) }
                }
                if (value == null) {
                    for (k in fallbackKeys) {
                        value = intent.getStringExtra(k)
                        if (value != null) break
                    }
                }
                val v = value?.trim()
                if (!v.isNullOrEmpty()) sink?.success(v)
            }
        }
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(r, filter, Context.RECEIVER_EXPORTED)
        } else {
            registerReceiver(r, filter)
        }
        receiver = r
    }

    private fun unregister() {
        receiver?.let {
            try {
                unregisterReceiver(it)
            } catch (_: Exception) {
            }
        }
        receiver = null
    }

    override fun onDestroy() {
        unregister()
        super.onDestroy()
    }
}
