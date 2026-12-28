from pathlib import Path

base = Path("app/src/main/java/at/unwetterradar/android")
main = base / "MainActivity.kt"
s = main.read_text()
s = s.replace('val location = remember(revision) { store.location() }', 'val location = store.location()')
s = s.replace('val warnings = remember(revision) { store.warnings() }', 'val warnings = store.warnings()')
s = s.replace('val updated = remember(revision) { store.lastUpdate() }', 'val updated = store.lastUpdate()')
s = s.replace('val forecast = remember(revision) { ForecastStore(appContext).read() }', 'val forecast = ForecastStore(appContext).read()')

imports = [
'import android.location.Address\n', 'import android.location.Geocoder\n',
'import android.os.Handler\n', 'import android.os.Looper\n',
'import java.util.Locale\n', 'import java.util.concurrent.Executors\n',
'import at.unwetterradar.android.widget.WidgetClockReceiver\n'
]
for imp in imports:
    if imp.strip() not in s:
        if imp.startswith('import at.unwetter'):
            anchor = 'import at.unwetterradar.android.worker.WarningRefreshWorker\n'
        elif imp.startswith('import java.'):
            anchor = 'import java.util.concurrent.TimeUnit\n'
        else:
            anchor = 'import android.os.Bundle\n'
        s = s.replace(anchor, anchor + imp, 1)
s = s.replace('        scheduleRefresh()\n', '        scheduleRefresh()\n        WidgetClockReceiver.schedule(this)\n', 1)

s = s.replace('''    var lat by remember { mutableStateOf("") }
    var lon by remember { mutableStateOf("") }
    var label by remember { mutableStateOf("") }
    var revision by remember { mutableIntStateOf(0) }
    var validationError by remember { mutableStateOf("") }''', '''    var placeQuery by remember { mutableStateOf("") }
    var placeResults by remember { mutableStateOf<List<Address>>(emptyList()) }
    var placeSearchStatus by remember { mutableStateOf("") }
    var searchingPlaces by remember { mutableStateOf(false) }
    var revision by remember { mutableIntStateOf(0) }
    val placeSearchExecutor = remember { Executors.newSingleThreadExecutor() }
    val mainHandler = remember { Handler(Looper.getMainLooper()) }''')

old = '''                            OutlinedTextField(value = label, onValueChange = { label = it }, label = { Text("Ortsname (optional)") }, modifier = Modifier.fillMaxWidth())
                            OutlinedTextField(value = lat, onValueChange = { lat = it }, label = { Text("Breitengrad") }, modifier = Modifier.fillMaxWidth())
                            OutlinedTextField(value = lon, onValueChange = { lon = it }, label = { Text("Längengrad") }, modifier = Modifier.fillMaxWidth())
                            if (validationError.isNotBlank()) Text(validationError, color = MaterialTheme.colorScheme.error)
                            Button(onClick = {
                                val a = lat.replace(',', '.').toDoubleOrNull()
                                val b = lon.replace(',', '.').toDoubleOrNull()
                                if (a != null && b != null && a in -90.0..90.0 && b in -180.0..180.0) {
                                    onManual(a, b, label)
                                    revision++
                                    validationError = ""
                                    locationExpanded = false
                                } else validationError = "Bitte gültige Koordinaten eingeben (z. B. 48,2082 und 16,3738)."
                            }, modifier = Modifier.fillMaxWidth()) { Text("Standort speichern") }'''
new = '''                            OutlinedTextField(
                                value = placeQuery,
                                onValueChange = { placeQuery = it },
                                label = { Text("Ort oder Postleitzahl suchen") },
                                singleLine = true,
                                modifier = Modifier.fillMaxWidth()
                            )
                            Button(
                                enabled = placeQuery.isNotBlank() && !searchingPlaces,
                                onClick = {
                                    searchingPlaces = true
                                    placeSearchStatus = "Suche läuft …"
                                    placeResults = emptyList()
                                    val query = placeQuery.trim()
                                    placeSearchExecutor.execute {
                                        val found = runCatching {
                                            Geocoder(appContext, Locale.getDefault()).getFromLocationName(query, 8).orEmpty()
                                        }.getOrDefault(emptyList())
                                        mainHandler.post {
                                            placeResults = found
                                            searchingPlaces = false
                                            placeSearchStatus = if (found.isEmpty()) "Kein Ort gefunden. Bitte Schreibweise prüfen." else "Bitte den passenden Ort auswählen:"
                                        }
                                    }
                                },
                                modifier = Modifier.fillMaxWidth()
                            ) { Text(if (searchingPlaces) "Suche …" else "Ort suchen") }
                            if (placeSearchStatus.isNotBlank()) Text(placeSearchStatus, style = MaterialTheme.typography.bodySmall)
                            placeResults.forEach { address ->
                                val displayName = address.getAddressLine(0) ?: address.locality ?: placeQuery
                                TextButton(
                                    onClick = {
                                        onManual(address.latitude, address.longitude, displayName)
                                        revision++
                                        placeResults = emptyList()
                                        placeSearchStatus = "Standort gespeichert."
                                        locationExpanded = false
                                    },
                                    modifier = Modifier.fillMaxWidth()
                                ) { Text(displayName) }
                            }'''
if old not in s:
    raise SystemExit("Standort-Koordinatenblock nicht gefunden.")
s = s.replace(old, new, 1)
s = s.replace('''else gpsStatus.value = "Kein Standort gefunden. Bitte Standortdienste einschalten und im Freien erneut versuchen – oder Breitengrad/Längengrad manuell eingeben."''',
'''else gpsStatus.value = "Kein GPS-Fix verfügbar. Bitte Standortdienste einschalten, die präzise Standortberechtigung erlauben und erneut versuchen. Alternativ den Ort über die Ortssuche auswählen."''')
main.write_text(s)

clock = base / "widget/WidgetClockReceiver.kt"
clock.write_text(r'''package at.unwetterradar.android.widget

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.SystemClock
import androidx.glance.appwidget.GlanceAppWidgetManager
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

class WidgetClockReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        if (intent?.action == Intent.ACTION_BOOT_COMPLETED) {
            schedule(context)
            return
        }
        val pending = goAsync()
        CoroutineScope(SupervisorJob() + Dispatchers.IO).launch {
            try {
                val manager = GlanceAppWidgetManager(context)
                manager.getGlanceIds(WarningWidget::class.java).forEach { id ->
                    WarningWidget().update(context, id)
                }
            } finally {
                pending.finish()
            }
        }
    }

    companion object {
        private const val ACTION_TICK = "at.unwetterradar.android.widget.CLOCK_TICK"
        fun schedule(context: Context) {
            val alarm = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager
            val intent = Intent(context, WidgetClockReceiver::class.java).setAction(ACTION_TICK)
            val pending = PendingIntent.getBroadcast(context, 4102, intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
            alarm.setInexactRepeating(AlarmManager.ELAPSED_REALTIME_WAKEUP,
                SystemClock.elapsedRealtime() + 60_000L, 60_000L, pending)
        }
    }
}
''', encoding="utf-8")

widget = base / "widget/WarningWidget.kt"
widget.write_text(r'''package at.unwetterradar.android.widget

import android.content.Context
import android.content.Intent
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.LocalSize
import androidx.glance.action.clickable
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.layout.*
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import at.unwetterradar.android.MainActivity
import at.unwetterradar.android.data.WarningStore
import at.unwetterradar.android.data.CurrentWeatherStore
import at.unwetterradar.android.data.ForecastStore
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class WarningWidget : GlanceAppWidget() {
    override val sizeMode = SizeMode.Exact

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val store = WarningStore(context)
        val location = store.location()
        val top = store.warnings().maxByOrNull { it.level }
        val last = store.lastUpdate()
        val weather = CurrentWeatherStore(context).read()
        val forecast = ForecastStore(context).read()
        val now = System.currentTimeMillis()
        val gpsZone = TimeZone.getTimeZone(weather?.timeZone ?: "Europe/Vienna")
        val isNight = weather != null && weather.sunrise > 0L && weather.sunset > 0L && (now < weather.sunrise || now >= weather.sunset)
        val widgetBackground = when { isNight -> Color(0xFF101A2B); (weather?.precipitation ?: 0.0) > 0.1 -> Color(0xFF263746); weather?.weatherCode == 0 -> Color(0xFF315C83); else -> Color(0xFF40515F) }
        val refreshIntent = Intent(context, MainActivity::class.java)
            .putExtra("refresh_now", true)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        provideContent {
            val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 1.0f
            Column(
                modifier = GlanceModifier.fillMaxSize().background(widgetBackground).padding((7 * scale).dp).clickable(actionStartActivity(Intent(context, MainActivity::class.java))),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(modifier = GlanceModifier.fillMaxWidth(), horizontalAlignment = Alignment.Start,
                    verticalAlignment = Alignment.CenterVertically) {
                    Column {
                        Text("TOM'S WETTER APP", style = TextStyle(color = ColorProvider(Color(0xFF90CAF9)), fontSize = (10 * scale).sp))
                        Text(SimpleDateFormat("EEE, dd.MM.yyyy · HH:mm", Locale.GERMANY).format(Date(now)),
                            style = TextStyle(color = ColorProvider(Color.White), fontSize = (9 * scale).sp))
                    }
                    Spacer(GlanceModifier.defaultWeight())
                    Text("↻ Aktualisieren", modifier = GlanceModifier.clickable(actionStartActivity(refreshIntent))
                        .padding(horizontal = (6 * scale).dp, vertical = (4 * scale).dp).background(Color(0xFF23466A)),
                        style = TextStyle(color = ColorProvider(Color.White), fontSize = (9 * scale).sp))
                }
                Text(location?.third ?: "Standort festlegen",
                    style = TextStyle(color = ColorProvider(Color(0xFFCFD8DC)), fontSize = (10 * scale).sp))
                if (weather != null) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(weather.symbol, style = TextStyle(fontSize = (23 * scale).sp))
                        Spacer(GlanceModifier.width((6 * scale).dp))
                        Column {
                            Text("%.1f °C".format(Locale.GERMANY, weather.temperature),
                                style = TextStyle(color = ColorProvider(Color.White), fontSize = (18 * scale).sp))
                            Text("Regen %.1f mm · Wind %.0f km/h".format(Locale.GERMANY, weather.precipitation, weather.windSpeed),
                                style = TextStyle(color = ColorProvider(Color(0xFFCFD8DC)), fontSize = (8 * scale).sp))
                            Text("Luftfeuchte " + weather.humidity + "%",
                                style = TextStyle(color = ColorProvider(Color(0xFFCFD8DC)), fontSize = (8 * scale).sp))
                        }
                    }
                } else Text("Aktuelles Wetter wird geladen …",
                    style = TextStyle(color = ColorProvider(Color(0xFFCFD8DC)), fontSize = (9 * scale).sp))
                Text("5-TAGE-PROGNOSE",
                    style = TextStyle(color = ColorProvider(Color(0xFF90CAF9)), fontSize = (9 * scale).sp))
                if (forecast != null) {
                    Row(modifier = GlanceModifier.fillMaxWidth(), horizontalAlignment = Alignment.Start) {
                        forecast.days.take(5).forEach { day ->
                            Column(modifier = GlanceModifier.defaultWeight().padding(vertical = (2 * scale).dp),
                                horizontalAlignment = Alignment.CenterHorizontally) {
                                val label = runCatching {
                                    SimpleDateFormat("EEE", Locale.GERMANY).format(
                                        SimpleDateFormat("yyyy-MM-dd", Locale.US).parse(day.date)!!)
                                }.getOrDefault(day.date.takeLast(5))
                                Text(label, style = TextStyle(color = ColorProvider(Color.White), fontSize = (8 * scale).sp))
                                Text(day.symbol, style = TextStyle(fontSize = (15 * scale).sp))
                                Text("%.0f°".format(Locale.GERMANY, day.max),
                                    style = TextStyle(color = ColorProvider(Color.White), fontSize = (9 * scale).sp))
                                Text("%.0f°".format(Locale.GERMANY, day.min),
                                    style = TextStyle(color = ColorProvider(Color(0xFFCFD8DC)), fontSize = (8 * scale).sp))
                                Text("%.1f mm".format(Locale.GERMANY, day.rain),
                                    style = TextStyle(color = ColorProvider(Color(0xFF90CAF9)), fontSize = (7 * scale).sp))
                            }
                        }
                    }
                } else Text("Prognose wird geladen …",
                    style = TextStyle(color = ColorProvider(Color(0xFFCFD8DC)), fontSize = (9 * scale).sp))
                val warningText = when {
                    location == null -> "Bitte Standort festlegen"
                    top == null -> "Keine aktive Unwetterwarnung"
                    else -> (when (top.level) { 3 -> "ROT"; 2 -> "ORANGE"; else -> "GELB" }) + " · " + top.type + ": " + top.title
                }
                Text(warningText, style = TextStyle(
                    color = ColorProvider(if (top == null) Color(0xFFB0BEC5) else Color(0xFFFFCC80)),
                    fontSize = (9 * scale).sp))
                if (last > 0) Text("Warnungen aktualisiert: " + SimpleDateFormat("HH:mm", Locale.GERMANY).format(Date(last)),
                    style = TextStyle(color = ColorProvider(Color.LightGray), fontSize = (8 * scale).sp))
            }
        }
    }
}

class WarningWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = WarningWidget()
}
''', encoding="utf-8")

info = Path("app/src/main/res/xml/warning_widget_info.xml")
x = info.read_text().replace('android:minHeight="170dp"', 'android:minHeight="110dp"')
info.write_text(x)

manifest = Path("app/src/main/AndroidManifest.xml")
m = manifest.read_text()
if 'android.permission.RECEIVE_BOOT_COMPLETED' not in m:
    m = m.replace('<application ', '<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />\n    <application ', 1)
receiver = '''        <receiver android:name=".widget.WidgetClockReceiver" android:enabled="true" android:exported="false">
            <intent-filter>
                <action android:name="at.unwetterradar.android.widget.CLOCK_TICK" />
                <action android:name="android.intent.action.BOOT_COMPLETED" />
            </intent-filter>
        </receiver>
'''
if 'WidgetClockReceiver' not in m:
    m = m.replace('    </application>', receiver + '    </application>', 1)
manifest.write_text(m)
print("GPS state refresh, place search, adaptive 4x2/4x3 widget and minute clock refresh applied.")


# If the one-shot location lookup has no cached fix, request a fresh GPS fix instead
# of failing immediately. This also handles first launch after install.
s = main.read_text()
gps_imports = [
    "import com.google.android.gms.location.LocationCallback\n",
    "import com.google.android.gms.location.LocationRequest\n",
    "import com.google.android.gms.location.LocationResult\n",
    "import com.google.android.gms.location.FusedLocationProviderClient\n",
    "import java.util.concurrent.atomic.AtomicBoolean\n"
]
for imp in gps_imports:
    if imp.strip() not in s:
        if imp.startswith("import java."):
            anchor = "import java.util.concurrent.TimeUnit\n"
        else:
            anchor = "import com.google.android.gms.location.LocationServices\n"
        s = s.replace(anchor, anchor + imp, 1)

import re
gps_pattern = re.compile(r'    @Suppress\("MissingPermission"\)\n    private fun fetchCurrentGps\(\) \{.*?\n    private fun saveGps', re.S)
gps_method = '''    @Suppress("MissingPermission")
    private fun fetchCurrentGps() {
        gpsStatus.value = "Standort wird ermittelt … Bitte GPS/Standort am Handy einschalten."
        val client = LocationServices.getFusedLocationProviderClient(this)
        val token = CancellationTokenSource()
        client.getCurrentLocation(Priority.PRIORITY_HIGH_ACCURACY, token.token)
            .addOnSuccessListener { location ->
                if (location != null) {
                    saveGps(location.latitude, location.longitude, "GPS-Standort")
                } else {
                    client.lastLocation
                        .addOnSuccessListener { last ->
                            if (last != null) saveGps(last.latitude, last.longitude, "Letzter GPS-Standort")
                            else requestFreshGpsFix(client)
                        }
                        .addOnFailureListener { requestFreshGpsFix(client) }
                }
            }
            .addOnFailureListener { requestFreshGpsFix(client) }
    }

    @Suppress("MissingPermission")
    private fun requestFreshGpsFix(client: FusedLocationProviderClient) {
        gpsStatus.value = "Noch kein gespeicherter GPS-Fix vorhanden – suche den aktuellen Standort …"
        val completed = AtomicBoolean(false)
        val request = LocationRequest.Builder(Priority.PRIORITY_HIGH_ACCURACY, 4000L)
            .setMaxUpdates(1)
            .build()
        val callback = object : LocationCallback() {
            override fun onLocationResult(result: LocationResult) {
                if (completed.compareAndSet(false, true)) {
                    client.removeLocationUpdates(this)
                    val fix = result.lastLocation
                    if (fix != null) saveGps(fix.latitude, fix.longitude, "GPS-Standort")
                    else gpsStatus.value = "GPS hat keinen Standort geliefert. Bitte Standortdienste und präzise Berechtigung prüfen."
                }
            }
        }
        client.requestLocationUpdates(request, callback, Looper.getMainLooper())
            .addOnFailureListener {
                if (completed.compareAndSet(false, true)) {
                    gpsStatus.value = "GPS-Abfrage fehlgeschlagen. Bitte Standortdienste und präzise Berechtigung prüfen."
                }
            }
        Handler(Looper.getMainLooper()).postDelayed({
            if (completed.compareAndSet(false, true)) {
                client.removeLocationUpdates(callback)
                gpsStatus.value = "GPS-Suche dauerte zu lange. Bitte Standortdienste einschalten und erneut versuchen."
            }
        }, 20000L)
    }

    private fun saveGps'''

s, count = gps_pattern.subn(gps_method, s, count=1)
if count != 1:
    raise SystemExit('GPS method could not be replaced')

# Resolve GPS coordinates to a locality name before saving the location.
save_pattern = re.compile(r'    private fun saveGps\(lat: Double, lon: Double, label: String\) \{.*?\n    \}', re.S)
save_method = '''    private fun saveGps(lat: Double, lon: Double, label: String) {
        gpsStatus.value = "GPS-Standort wird einem Ortsnamen zugeordnet …"
        Executors.newSingleThreadExecutor().execute {
            val placeName = runCatching {
                Geocoder(this, Locale.getDefault()).getFromLocation(lat, lon, 1)
                    ?.firstOrNull()
                    ?.let { address -> address.locality ?: address.subAdminArea ?: address.subLocality ?: address.adminArea }
            }.getOrNull()?.takeIf { it.isNotBlank() } ?: "Aktueller Standort"
            runOnUiThread {
                store.saveLocation(lat, lon, placeName, false)
                gpsStatus.value = "Gespeicherter Standort: " + placeName
                enqueueRefresh()
            }
        }
    }'''
s, save_count = save_pattern.subn(save_method, s, count=1)
if save_count != 1:
    raise SystemExit("saveGps method could not be replaced")
main.write_text(s)


# --- Final widget refinements: GPS-local clock, real 4x3 scaling, night icon and in-widget refresh ---
weather_path = base / "data/CurrentWeather.kt"
w = weather_path.read_text(encoding="utf-8")
w = w.replace(
'''data class CurrentWeather(val temperature:Double,val humidity:Int,val precipitation:Double,val windSpeed:Double,val weatherCode:Int,val updatedAt:Long) {
 val symbol:String get()=when(weatherCode){0->"☀️";1->"🌤️";2->"⛅";3->"☁️";45,48->"🌫️";51,53,55,56,57->"🌦️";61,63,65,66,67,80,81,82->"🌧️";71,73,75,77,85,86->"🌨️";95,96,99->"⛈️";else->"🌡️"}
}''',
'''data class CurrentWeather(val temperature:Double,val humidity:Int,val precipitation:Double,val windSpeed:Double,val weatherCode:Int,val updatedAt:Long,val sunrise:Long,val sunset:Long,val timeZone:String) {
 private val night:Boolean get() = sunrise > 0L && sunset > 0L && (System.currentTimeMillis() < sunrise || System.currentTimeMillis() >= sunset)
 val symbol:String get() {
  val daySymbol = when(weatherCode){0->"☀️";1->"🌤️";2->"⛅";3->"☁️";45,48->"🌫️";51,53,55,56,57->"🌦️";61,63,65,66,67,80,81,82->"🌧️";71,73,75,77,85,86->"🌨️";95,96,99->"⛈️";else->"🌡️"}
  return if(night) when(weatherCode){0->"🌙";1->"🌙";2->"☁️🌙";else->daySymbol} else daySymbol
 }
}''')
w = w.replace(
'''fun save(w:CurrentWeather){p.edit().putFloat("t",w.temperature.toFloat()).putInt("h",w.humidity).putFloat("p",w.precipitation.toFloat()).putFloat("w",w.windSpeed.toFloat()).putInt("c",w.weatherCode).putLong("u",w.updatedAt).apply()}
 fun read():CurrentWeather?{if(!p.contains("u"))return null;return CurrentWeather(p.getFloat("t",0f).toDouble(),p.getInt("h",0),p.getFloat("p",0f).toDouble(),p.getFloat("w",0f).toDouble(),p.getInt("c",-1),p.getLong("u",0L))}''',
'''fun save(w:CurrentWeather){p.edit().putFloat("t",w.temperature.toFloat()).putInt("h",w.humidity).putFloat("p",w.precipitation.toFloat()).putFloat("w",w.windSpeed.toFloat()).putInt("c",w.weatherCode).putLong("u",w.updatedAt).putLong("sunrise",w.sunrise).putLong("sunset",w.sunset).putString("timezone",w.timeZone).apply()}
 fun read():CurrentWeather?{if(!p.contains("u"))return null;return CurrentWeather(p.getFloat("t",0f).toDouble(),p.getInt("h",0),p.getFloat("p",0f).toDouble(),p.getFloat("w",0f).toDouble(),p.getInt("c",-1),p.getLong("u",0L),p.getLong("sunrise",0L),p.getLong("sunset",0L),p.getString("timezone","Europe/Vienna") ?: "Europe/Vienna")}''')
old_api = '''  val url="https://api.open-meteo.com/v1/forecast?latitude=$lat&longitude=$lon&current=temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m&timezone=auto"
  val req=Request.Builder().url(url).header("Accept","application/json").build()
  client.newCall(req).execute().use{response->if(!response.isSuccessful)error("HTTP ${response.code}");val c=JSONObject(response.body?.string()?:error("Empty response")).getJSONObject("current");return CurrentWeather(c.getDouble("temperature_2m"),c.getInt("relative_humidity_2m"),c.getDouble("precipitation"),c.getDouble("wind_speed_10m"),c.getInt("weather_code"),System.currentTimeMillis())}'''
new_api = '''            val url="https://api.open-meteo.com/v1/forecast?latitude=$lat&longitude=$lon&current=temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m&daily=sunrise,sunset&forecast_days=1&timezone=auto"
            val req=Request.Builder().url(url).header("Accept","application/json").build()
            client.newCall(req).execute().use{response->
             if(!response.isSuccessful)error("HTTP \${response.code}")
             val root=JSONObject(response.body?.string()?:error("Empty response"))
             val c=root.getJSONObject("current")
             val zone=root.optString("timezone","Europe/Vienna")
             val daily=root.optJSONObject("daily")
             fun sunMillis(key:String):Long=runCatching {
              val raw=daily?.getJSONArray(key)?.optString(0).orEmpty()
              val parser=java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm",java.util.Locale.US)
              parser.timeZone=java.util.TimeZone.getTimeZone(zone)
              parser.parse(raw)?.time ?: 0L
             }.getOrDefault(0L)
             return CurrentWeather(c.getDouble("temperature_2m"),c.getInt("relative_humidity_2m"),c.getDouble("precipitation"),c.getDouble("wind_speed_10m"),c.getInt("weather_code"),System.currentTimeMillis(),sunMillis("sunrise"),sunMillis("sunset"),zone)
            }'''
if old_api not in w:
    raise SystemExit("Open-Meteo current weather API block not found; refusing incomplete sunrise/sunset patch")
w = w.replace(old_api, new_api, 1)
weather_path.write_text(w, encoding="utf-8")

widget_path = base / "widget/WarningWidget.kt"
g = widget_path.read_text(encoding="utf-8")
# Normalize widget imports after the generated source has been patched.
# Rebuild the affected imports as real Python source lines (never escaped literal text).
lines = g.splitlines()
lines = [line for line in lines if line not in {
    "import androidx.glance.appwidget.action.actionStartActivity",
    "import androidx.glance.appwidget.action.actionSendBroadcast",
    "import at.unwetterradar.android.MainActivity",
    "import androidx.glance.appwidget.SizeMode"
}]
insert_at = next((i for i, line in enumerate(lines) if line.startswith("import androidx.glance.appwidget.GlanceAppWidgetReceiver")), -1)
if insert_at < 0:
    raise SystemExit("GlanceAppWidgetReceiver import missing")
lines[insert_at + 1:insert_at + 1] = [
    "import androidx.glance.appwidget.SizeMode",
    "import androidx.glance.appwidget.action.actionSendBroadcast",
    "import androidx.glance.appwidget.action.actionStartActivity",
    "import at.unwetterradar.android.MainActivity",
]
g = "\n".join(lines) + "\n"
g = g.replace("import java.util.Locale\n", "import java.util.Locale\nimport java.util.TimeZone\n")
g = g.replace('''        val refreshIntent = Intent(context, MainActivity::class.java)
            .putExtra("refresh_now", true)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)''',
'''        val refreshIntent = Intent(context, WidgetClockReceiver::class.java)
            .setAction(WidgetClockReceiver.ACTION_REFRESH)''')
g = g.replace("LocalSize.current.height >= 205.dp) 1.20f else 1.0f", "LocalSize.current.height >= 145.dp) 1.40f else 1.0f")
g = g.replace("actionStartActivity(refreshIntent)", "actionSendBroadcast(refreshIntent)")
g = g.replace('''                Row(
                    modifier = GlanceModifier.fillMaxWidth(),''',
'''                Row(
                    modifier = GlanceModifier.fillMaxWidth(),''',1)
g = g.replace('''Text(SimpleDateFormat("EEE, dd.MM.yyyy · HH:mm", Locale.GERMANY).format(Date(now)),''',
'''Text("GPS-Ortszeit · " + SimpleDateFormat("EEE, dd.MM.yyyy · HH:mm", Locale.GERMANY).apply { timeZone = gpsZone }.format(Date(now)),''',1)
widget_path.write_text(g, encoding="utf-8")

# The refresh action is handled directly by a receiver and enqueues the existing
# background worker; no Activity is launched from the widget.
clock_path = base / "widget/WidgetClockReceiver.kt"
c = clock_path.read_text(encoding="utf-8")
c = c.replace("import kotlinx.coroutines.launch\n", '''import kotlinx.coroutines.launch
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import at.unwetterradar.android.worker.WarningRefreshWorker
''')
c = c.replace('''        if (intent?.action == Intent.ACTION_BOOT_COMPLETED) {
            schedule(context)
            return
        }
        val pending = goAsync()''',
'''        if (intent?.action == Intent.ACTION_BOOT_COMPLETED) {
            schedule(context)
            return
        }
        if (intent?.action == ACTION_REFRESH) {
            WorkManager.getInstance(context).enqueue(
                OneTimeWorkRequestBuilder<WarningRefreshWorker>().build()
            )
            return
        }
        val pending = goAsync()''')
c = c.replace('''        private const val ACTION_TICK = "at.unwetterradar.android.widget.CLOCK_TICK"''',
'''        private const val ACTION_TICK = "at.unwetterradar.android.widget.CLOCK_TICK"
        const val ACTION_REFRESH = "at.unwetterradar.android.widget.REFRESH"''')
clock_path.write_text(c, encoding="utf-8")

# Allow launcher vertical resizing; Android's 4x3 size is 170dp and now triggers
# the larger typography, iconography, spacing and padding above.
info = Path("app/src/main/res/xml/warning_widget_info.xml")
x = info.read_text(encoding="utf-8")
if 'android:resizeMode="horizontal|vertical"' not in x:
    x = x.replace('android:resizeMode="horizontal"', 'android:resizeMode="horizontal|vertical"')
if 'android:minResizeHeight=' not in x:
    x = x.replace('android:minHeight="110dp"', 'android:minHeight="110dp"\n    android:minResizeHeight="110dp"')
if 'android:maxResizeHeight=' not in x:
    x = x.replace('android:minResizeHeight="110dp"', 'android:minResizeHeight="110dp"\n    android:maxResizeHeight="280dp"')
info.write_text(x, encoding="utf-8")
print("GPS-local time, sunrise/sunset-aware night icons, scaled 4x3 content and widget-only refresh applied.")


# Compact 4x2 rendering and remove only the visible GPS caption; keep GPS timezone.
widget_path = base / "widget/WarningWidget.kt"
g = widget_path.read_text(encoding="utf-8")
g = g.replace(
    'Text("GPS-Ortszeit · " + SimpleDateFormat("EEE, dd.MM.yyyy · HH:mm", Locale.GERMANY).apply { timeZone = gpsZone }.format(Date(now)),',
    'Text(SimpleDateFormat("EEE, dd.MM.yyyy · HH:mm", Locale.GERMANY).apply { timeZone = gpsZone }.format(Date(now)),'
)
g = g.replace(
    'val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 1.0f',
    'val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.62f'
)
widget_path.write_text(g, encoding="utf-8")
print("4x2 compact rendering and GPS caption removal applied.")


# Final regression fix: force compact typography on short widgets and use
# exact minute boundaries for the live clock (with safe fallback on restricted devices).
widget_path = base / "widget/WarningWidget.kt"
g = widget_path.read_text(encoding="utf-8")
g = g.replace(
    'val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.62f',
    'val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.88f'
)
g = g.replace(
    'val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 1.0f',
    'val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.88f'
)
g = g.replace(
    'val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.48f',
    'val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.88f'
)
g = g.replace(
    'val scale = if (LocalSize.current.height >= 145.dp) 1.55f else 0.48f',
    'val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.88f'
)
widget_path.write_text(g, encoding="utf-8")

clock_path = base / "widget/WidgetClockReceiver.kt"
clock_path.write_text(r'''package at.unwetterradar.android.widget

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.SystemClock
import androidx.glance.appwidget.GlanceAppWidgetManager
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

class WidgetClockReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        if (intent?.action == Intent.ACTION_BOOT_COMPLETED ||
            intent?.action == Intent.ACTION_TIME_CHANGED ||
            intent?.action == Intent.ACTION_TIMEZONE_CHANGED ||
            intent?.action == "android.app.action.SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED") {
            schedule(context)
            return
        }
        schedule(context)
        val pending = goAsync()
        CoroutineScope(SupervisorJob() + Dispatchers.IO).launch {
            try {
                val manager = GlanceAppWidgetManager(context)
                manager.getGlanceIds(WarningWidget::class.java).forEach { id ->
                    WarningWidget().update(context, id)
                }
            } finally {
                pending.finish()
            }
        }
    }

    companion object {
        private const val ACTION_TICK = "at.unwetterradar.android.widget.CLOCK_TICK"
        fun schedule(context: Context) {
            val alarm = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager
            val intent = Intent(context, WidgetClockReceiver::class.java).setAction(ACTION_TICK)
            val pending = PendingIntent.getBroadcast(context, 4102, intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
            val nextMinute = ((System.currentTimeMillis() / 60000L) + 1L) * 60000L
            val triggerElapsed = SystemClock.elapsedRealtime() + (nextMinute - System.currentTimeMillis()).coerceAtLeast(1000L)
            if (android.os.Build.VERSION.SDK_INT >= 31 && !alarm.canScheduleExactAlarms()) {
                // Ask for Android 12+ exact-alarm access while the app is visible.
                if (context is android.app.Activity) {
                    val settingsIntent = Intent(android.provider.Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM)
                        .setData(android.net.Uri.parse("package:" + context.packageName))
                    runCatching { context.startActivity(settingsIntent) }
                }
                alarm.setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, triggerElapsed, pending)
            } else {
                alarm.setExactAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, triggerElapsed, pending)
            }
        }
    }
}
''', encoding="utf-8")

manifest = Path("app/src/main/AndroidManifest.xml")
m = manifest.read_text(encoding="utf-8")
if "android.permission.SCHEDULE_EXACT_ALARM" not in m:
    m = m.replace('<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />',
                  '<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />\n    <uses-permission android:name="android.permission.SCHEDULE_EXACT_ALARM" />')
if 'android.intent.action.TIME_SET' not in m:
    m = m.replace('<action android:name="android.intent.action.BOOT_COMPLETED" />',
                  '<action android:name="android.intent.action.BOOT_COMPLETED" />\n                <action android:name="android.intent.action.TIME_SET" />\n                <action android:name="android.intent.action.TIMEZONE_CHANGED" />\n                <action android:name="android.app.action.SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED" />')
manifest.write_text(m, encoding="utf-8")
print("Short-widget scale reduced; clock now schedules minute-aligned exact alarms where Android permits.")


# Ensure the widget's refresh broadcast action exists in the final generated receiver.
clock_path = base / "widget/WidgetClockReceiver.kt"
c = clock_path.read_text(encoding="utf-8")
if "const val ACTION_REFRESH" not in c:
    c = c.replace(
        'private const val ACTION_TICK = "at.unwetterradar.android.widget.CLOCK_TICK"',
        'private const val ACTION_TICK = "at.unwetterradar.android.widget.CLOCK_TICK"\n        const val ACTION_REFRESH = "at.unwetterradar.android.widget.REFRESH"'
    )
if "intent?.action == ACTION_REFRESH" not in c:
    c = c.replace(
        '        schedule(context)\n        val pending = goAsync()',
        '        if (intent?.action == ACTION_REFRESH) {\n            androidx.work.WorkManager.getInstance(context).enqueue(\n                androidx.work.OneTimeWorkRequestBuilder<at.unwetterradar.android.worker.WarningRefreshWorker>().build()\n            )\n            return\n        }\n        schedule(context)\n        val pending = goAsync()'
    )
clock_path.write_text(c, encoding="utf-8")
print("Widget refresh receiver action verified and generated.")


# --- ORF editorial cleanup and GPS federal-state selection ---
# Save the locality together with the Austrian federal state derived from reverse geocoding.
main_text = main.read_text(encoding="utf-8")
main_text = main_text.replace(
'''            val placeName = runCatching {
                Geocoder(this, Locale.getDefault()).getFromLocation(lat, lon, 1)
                    ?.firstOrNull()
                    ?.let { address -> address.locality ?: address.subAdminArea ?: address.subLocality ?: address.adminArea }
            }.getOrNull()?.takeIf { it.isNotBlank() } ?: "Aktueller Standort"
            runOnUiThread {
                store.saveLocation(lat, lon, placeName, false)
                gpsStatus.value = "Gespeicherter Standort: " + placeName''',
'''            val address = runCatching {
                Geocoder(this, Locale.GERMAN).getFromLocation(lat, lon, 1)?.firstOrNull()
            }.getOrNull()
            val placeName = (address?.locality ?: address?.subAdminArea ?: address?.subLocality
                ?: address?.adminArea)?.takeIf { it.isNotBlank() } ?: "Aktueller Standort"
            val state = address?.adminArea?.takeIf { it.isNotBlank() }
            val displayName = if (state != null && !placeName.equals(state, ignoreCase = true))
                "$placeName · $state" else placeName
            runOnUiThread {
                store.saveLocation(lat, lon, displayName, false)
                gpsStatus.value = "Gespeicherter Standort: " + displayName'''
)
main_text = main_text.replace(
    'Text("ORF-Wetterredaktion", style = MaterialTheme.typography.titleMedium)',
    'Text("ORF-Wetterredaktion · " + (location?.third ?: "Bundesland wird ermittelt"), style = MaterialTheme.typography.titleMedium)'
)
main.write_text(main_text, encoding="utf-8")

# Prefer the reverse-geocoded Austrian federal state over approximate coordinate boxes.
forecast_path = base / "data/Forecast.kt"
forecast_text = forecast_path.read_text(encoding="utf-8")
forecast_text = forecast_text.replace(
    'fun load(lat:Double,lon:Double):Pair<List<DayForecast>,String> {',
    'fun load(lat:Double,lon:Double,stateName:String? = null):Pair<List<DayForecast>,String> {'
)
forecast_text = forecast_text.replace(
'''        val region=when {
            lat>=48.18 && lon in 16.20..16.60 -> "wien"
            lat>=48.0 && lon>=15.0 -> "niederoesterreich"
            lat>=48.0 && lon<15.0 -> "oberoesterreich"
            lat>=47.6 && lon<13.5 -> "salzburg"
            lat>=46.8 && lon<12.5 -> "tirol"
            lon<10.7 -> "vorarlberg"
            lat<47.1 && lon>=13.5 && lon<15.5 -> "kaernten"
            lat<47.8 && lon>=14.5 && lon<16.5 -> "steiermark"
            lat<48.0 && lon>=16.2 -> "burgenland"
            else -> "oes"
        }''',
'''        val normalizedState = stateName?.lowercase()?.replace("ö", "oe")?.replace("ä", "ae")?.replace("ü", "ue")
        val region = when {
            normalizedState?.contains("wien") == true -> "wien"
            normalizedState?.contains("niederoesterreich") == true || normalizedState?.contains("lower austria") == true -> "niederoesterreich"
            normalizedState?.contains("burgenland") == true -> "burgenland"
            normalizedState?.contains("steiermark") == true || normalizedState?.contains("styria") == true -> "steiermark"
            normalizedState?.contains("kaernten") == true || normalizedState?.contains("carinthia") == true -> "kaernten"
            normalizedState?.contains("oberoesterreich") == true || normalizedState?.contains("upper austria") == true -> "oberoesterreich"
            normalizedState?.contains("salzburg") == true -> "salzburg"
            normalizedState?.contains("tirol") == true || normalizedState?.contains("tyrol") == true -> "tirol"
            normalizedState?.contains("vorarlberg") == true -> "vorarlberg"
            lat>=48.18 && lon in 16.20..16.60 -> "wien"
            lat>=48.0 && lon>=15.0 -> "niederoesterreich"
            lat>=48.0 && lon<15.0 -> "oberoesterreich"
            lat>=47.6 && lon<13.5 -> "salzburg"
            lat>=46.8 && lon<12.5 -> "tirol"
            lon<10.7 -> "vorarlberg"
            lat<47.1 && lon>=13.5 && lon<15.5 -> "kaernten"
            lat<47.8 && lon>=14.5 && lon<16.5 -> "steiermark"
            lat<48.0 && lon>=16.2 -> "burgenland"
            else -> "oes"
        }'''
)
forecast_text = forecast_text.replace(
'''        val lines=text?.lines()?.map { it.replace(Regex("\\s+")," ").trim() }?.filter { it.length>55 }?.distinct().orEmpty()''',
'''        val lines=text?.lines()?.map { it.replace(Regex("\\s+")," ").trim() }
            ?.filter { line ->
                line.length > 55 &&
                !Regex("(?i)(data-[a-z0-9_-]+|[a-f0-9]{8,}|[A-Z]{2,}[_-]?[0-9]{2,}|\\\\b(code|codes|json|javascript|stylesheet|class|id)\\\\b)").containsMatchIn(line) &&
                line.count { it.isLetter() } > line.count { it.isDigit() }
            }?.distinct().orEmpty()'''
)
forecast_text = forecast_text.replace(
    '?.filter { it.length>55 }?.distinct().orEmpty()',
    '''?.filter { line ->
                line.length > 55 &&
                !Regex("(?i)(data-[a-z0-9_-]+|[a-f0-9]{8,}|[A-Z]{2,}[_-]?[0-9]{2,}|\\\\b(code|codes|json|javascript|stylesheet|class|id)\\\\b)").containsMatchIn(line) &&
                line.count { it.isLetter() } > line.count { it.isDigit() }
            }?.distinct().orEmpty()'''
)
forecast_path.write_text(forecast_text, encoding="utf-8")

# Pass the real federal state from Android's geocoder into the ORF region selection.
worker_path = base / "worker/WarningRefreshWorker.kt"
worker_text = worker_path.read_text(encoding="utf-8")
if "import android.location.Geocoder" not in worker_text:
    worker_text = worker_text.replace("import android.content.Context", "import android.content.Context\nimport android.location.Geocoder\nimport java.util.Locale", 1)
worker_text = worker_text.replace(
    'runCatching { val forecast = ForecastApi().load(location.first, location.second); ForecastStore(applicationContext).save(forecast.first, forecast.second) }',
    '''runCatching {
                val state = Geocoder(applicationContext, Locale.GERMAN)
                    .getFromLocation(location.first, location.second, 1)?.firstOrNull()?.adminArea
                val forecast = ForecastApi().load(location.first, location.second, state)
                ForecastStore(applicationContext).save(forecast.first, forecast.second)
            }'''
)
worker_path.write_text(worker_text, encoding="utf-8")
print("ORF editorial code filtering and GPS federal-state forecast selection applied.")
