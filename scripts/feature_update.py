from pathlib import Path
base=Path("app/src/main/java/at/unwetterradar/android")
p=base/"data/WarningStore.kt"; s=p.read_text()
if "fun saveHomeLocation" not in s:
 s=s.replace('    fun isManualLocation() = prefs.getBoolean("manual_location", false)\n', '''    fun isManualLocation() = prefs.getBoolean("manual_location", false)
    fun saveHomeLocation(lat:Double,lon:Double,label:String){prefs.edit().putString("home_lat",lat.toString()).putString("home_lon",lon.toString()).putString("home_label",label).apply()}
    fun homeLocation():Triple<Double,Double,String>? { val a=prefs.getString("home_lat",null)?.toDoubleOrNull()?:return null; val b=prefs.getString("home_lon",null)?.toDoubleOrNull()?:return null; return Triple(a,b,prefs.getString("home_label","Zuhause")?:"Zuhause") }
    fun setWidgetUsesHome(v:Boolean){prefs.edit().putBoolean("widget_uses_home",v).apply()}
    fun widgetUsesHome()=prefs.getBoolean("widget_uses_home",false)
    fun widgetLocation():Triple<Double,Double,String>?=if(widgetUsesHome()) homeLocation()?:location() else location()
    fun saveDailyForecastSettings(target:String,morning:Boolean,evening:Boolean){prefs.edit().putString("daily_target",target).putBoolean("daily_morning",morning).putBoolean("daily_evening",evening).apply()}
    fun dailyTarget()=prefs.getString("daily_target","current")?:"current"
    fun dailyMorningEnabled()=prefs.getBoolean("daily_morning",false)
    fun dailyEveningEnabled()=prefs.getBoolean("daily_evening",false)
    fun saveDailyCustomLocation(lat:Double,lon:Double,label:String){prefs.edit().putString("daily_custom_lat",lat.toString()).putString("daily_custom_lon",lon.toString()).putString("daily_custom_label",label).apply()}
    fun dailyCustomLocation():Triple<Double,Double,String>? { val a=prefs.getString("daily_custom_lat",null)?.toDoubleOrNull()?:return null; val b=prefs.getString("daily_custom_lon",null)?.toDoubleOrNull()?:return null; return Triple(a,b,prefs.getString("daily_custom_label","Wunschort")?:"Wunschort") }
''')
p.write_text(s)
p=base/"MainActivity.kt"; s=p.read_text()
s=s.replace("PeriodicWorkRequestBuilder<WarningRefreshWorker>(15, TimeUnit.MINUTES)","PeriodicWorkRequestBuilder<WarningRefreshWorker>(60, TimeUnit.MINUTES)")
s=s.replace("        WidgetClockReceiver.schedule(this)","        WidgetClockReceiver.schedule(this)\n        at.unwetterradar.android.widget.DailyForecastScheduler.schedule(this)",1)
anchor='''                Spacer(Modifier.height(16.dp))
                Card(Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp)) {
                        Text("5-Tage-Prognose"'''
panel='''                Spacer(Modifier.height(12.dp))
                var widgetHome by remember { mutableStateOf(store.widgetUsesHome()) }
                Card(Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp)) {
                        Text("Zuhause", style = MaterialTheme.typography.titleMedium)
                        Text(store.homeLocation()?.third ?: "Noch kein Zuhause gespeichert", style = MaterialTheme.typography.bodySmall)
                        Button(onClick = { location?.let { store.saveHomeLocation(it.first,it.second,it.third); revision++ } }, enabled = location != null, modifier = Modifier.fillMaxWidth()) { Text("Aktuellen Ort als Zuhause speichern") }
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text("Zuhause im Widget anzeigen", modifier = Modifier.weight(1f))
                            Switch(checked = widgetHome, onCheckedChange = { widgetHome=it; store.setWidgetUsesHome(it); WorkManager.getInstance(appContext).enqueue(OneTimeWorkRequestBuilder<WarningRefreshWorker>().build()); revision++ })
                        }
                    }
                }
                var dailyTarget by remember { mutableStateOf(store.dailyTarget()) }
                var morningOn by remember { mutableStateOf(store.dailyMorningEnabled()) }
                var eveningOn by remember { mutableStateOf(store.dailyEveningEnabled()) }
                var customPlace by remember { mutableStateOf(store.dailyCustomLocation()?.third ?: "") }
                Card(Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp)) {
                        Text("Tägliche Wetter-Prognose", style = MaterialTheme.typography.titleMedium)
                        Text("Push-Benachrichtigungen", style = MaterialTheme.typography.bodySmall)
                        listOf("current" to "Aktueller Standort","home" to "Zuhause","custom" to "Frei wählbarer Ort").forEach { (key,label) ->
                            Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                                RadioButton(selected=dailyTarget==key,onClick={ dailyTarget=key; store.saveDailyForecastSettings(dailyTarget,morningOn,eveningOn); at.unwetterradar.android.widget.DailyForecastScheduler.schedule(appContext) })
                                Text(label)
                            }
                        }
                        if (dailyTarget=="custom") {
                            OutlinedTextField(value=customPlace,onValueChange={customPlace=it},label={Text("Ort oder Postleitzahl")},singleLine=true,modifier=Modifier.fillMaxWidth())
                            Button(enabled=customPlace.isNotBlank(),onClick={
                                placeSearchExecutor.execute {
                                    val found=runCatching { Geocoder(appContext,Locale.GERMAN).getFromLocationName(customPlace.trim(),1)?.firstOrNull() }.getOrNull()
                                    mainHandler.post { if(found!=null) { val name=found.locality?:found.subAdminArea?:found.getAddressLine(0)?:customPlace; store.saveDailyCustomLocation(found.latitude,found.longitude,name); customPlace=name; placeSearchStatus="Prognose-Ort gespeichert: "+name } else placeSearchStatus="Ort nicht gefunden." }
                                }
                            },modifier=Modifier.fillMaxWidth()){Text("Ort speichern")}
                            if(store.dailyCustomLocation()!=null) Text("Ausgewählt: "+store.dailyCustomLocation()!!.third,style=MaterialTheme.typography.bodySmall)
                            if(placeSearchStatus.isNotBlank()) Text(placeSearchStatus,style=MaterialTheme.typography.bodySmall)
                        }
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween,verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                            Text("06:30 · Heutiger Tag")
                            Switch(checked=morningOn,onCheckedChange={morningOn=it;store.saveDailyForecastSettings(dailyTarget,morningOn,eveningOn);at.unwetterradar.android.widget.DailyForecastScheduler.schedule(appContext)})
                        }
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween,verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                            Text("16:30 · Heute Nacht und morgen")
                            Switch(checked=eveningOn,onCheckedChange={eveningOn=it;store.saveDailyForecastSettings(dailyTarget,morningOn,eveningOn);at.unwetterradar.android.widget.DailyForecastScheduler.schedule(appContext)})
                        }
                        Text("Für automatische GPS-Aktualisierung bitte in den Android-App-Einstellungen den Hintergrund-Standort erlauben.",style=MaterialTheme.typography.bodySmall)
                        TextButton(onClick={ appContext.startActivity(android.content.Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,android.net.Uri.parse("package:"+appContext.packageName)).addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK)) }) { Text("Android-Berechtigungen öffnen") }
                    }
                }
                Spacer(Modifier.height(16.dp))
                Card(Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp)) {
                        Text("5-Tage-Prognose"'''
if "Tägliche Wetter-Prognose" not in s:
 if anchor not in s: raise SystemExit("Dashboard insertion point missing")
 s=s.replace(anchor,panel,1)
p.write_text(s)
p=base/"widget/WarningWidget.kt"; p.write_text(p.read_text().replace("val location = store.location()","val location = store.widgetLocation()"))
worker=r'''package at.unwetterradar.android.worker
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Geocoder
import androidx.core.content.ContextCompat
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import at.unwetterradar.android.data.*
import at.unwetterradar.android.widget.WarningWidget
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import com.google.android.gms.tasks.Tasks
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.Locale
import java.util.concurrent.TimeUnit
class WarningRefreshWorker(appContext:Context,params:WorkerParameters):CoroutineWorker(appContext,params) {
 override suspend fun doWork()=withContext(Dispatchers.IO) {
  val store=WarningStore(applicationContext)
  try {
   if((inputData.getBoolean("refresh_location",false)||!store.isManualLocation()) && hasLocationPermission()) runCatching { refreshGps(store) }
   val observation=store.location()?:return@withContext Result.success()
   val wx=store.widgetLocation()?:observation
   runCatching { CurrentWeatherStore(applicationContext).save(OpenMeteoApi().current(wx.first,wx.second)) }
   runCatching { val state=Geocoder(applicationContext,Locale.GERMAN).getFromLocation(wx.first,wx.second,1)?.firstOrNull()?.adminArea; val f=ForecastApi().load(wx.first,wx.second,state); ForecastStore(applicationContext).save(f.first,f.second) }
   val result=GeoSphereApi().warningsWithinRadius(observation.first,observation.second,20.0)
   val previous=store.previousFingerprints(); val current=result.warnings.map{it.fingerprint}.toSet()
   val changed=result.warnings.filter{it.fingerprint !in previous}
   store.saveWarnings(result); store.saveFingerprints(current)
   if(previous.isNotEmpty()) notifyChanges(observation.third,changed)
   val manager=GlanceAppWidgetManager(applicationContext); manager.getGlanceIds(WarningWidget::class.java).forEach{WarningWidget().update(applicationContext,it)}
   Result.success()
  } catch(_:Exception){Result.retry()}
 }
 private fun hasLocationPermission()=ContextCompat.checkSelfPermission(applicationContext,Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED || ContextCompat.checkSelfPermission(applicationContext,Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED
 @Suppress("MissingPermission")
 private fun refreshGps(store:WarningStore) {
  val client=LocationServices.getFusedLocationProviderClient(applicationContext); val token=CancellationTokenSource()
  val fix=runCatching{Tasks.await(client.getCurrentLocation(Priority.PRIORITY_BALANCED_POWER_ACCURACY,token.token),25,TimeUnit.SECONDS)}.getOrNull() ?: runCatching{Tasks.await(client.lastLocation,15,TimeUnit.SECONDS)}.getOrNull() ?: return
  val address=runCatching{Geocoder(applicationContext,Locale.GERMAN).getFromLocation(fix.latitude,fix.longitude,1)?.firstOrNull()}.getOrNull()
  val place=address?.locality?:address?.subAdminArea?:address?.subLocality?:"Aktueller Standort"; val state=address?.adminArea
  store.saveLocation(fix.latitude,fix.longitude,if(!state.isNullOrBlank()&&!place.equals(state,true)) "$place · $state" else place,false)
 }
 private fun notifyChanges(place:String,changes:List<WarningItem>) {
  if(changes.isEmpty())return
  val id="weather_warnings"
  if(android.os.Build.VERSION.SDK_INT>=26){val nm=applicationContext.getSystemService(Context.NOTIFICATION_SERVICE) as android.app.NotificationManager;nm.createNotificationChannel(android.app.NotificationChannel(id,"Wetterwarnungen",android.app.NotificationManager.IMPORTANCE_HIGH))}
  val top=changes.maxByOrNull{it.level}?:return; val level=when(top.level){3->"Rot";2->"Orange";else->"Gelb"}
  val n=androidx.core.app.NotificationCompat.Builder(applicationContext,id).setSmallIcon(android.R.drawable.ic_dialog_alert).setContentTitle(level+": "+top.type).setContentText(place+" – "+top.title).setStyle(androidx.core.app.NotificationCompat.BigTextStyle().bigText(changes.take(3).joinToString("\n"){it.title+" ("+it.municipality+")"})).setAutoCancel(true).build()
  runCatching{androidx.core.app.NotificationManagerCompat.from(applicationContext).notify(7101,n)}
 }
}
'''
(base/"worker/WarningRefreshWorker.kt").write_text(worker)
scheduler=r'''package at.unwetterradar.android.widget
import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import at.unwetterradar.android.data.WarningStore
import at.unwetterradar.android.worker.DailyForecastWorker
import java.util.Calendar
object DailyForecastScheduler {
 fun schedule(context:Context){val s=WarningStore(context);setAlarm(context,630,6,30,s.dailyMorningEnabled(),"morning");setAlarm(context,1630,16,30,s.dailyEveningEnabled(),"evening")}
 fun scheduleNext(context:Context,period:String){val s=WarningStore(context);if(period=="morning")setAlarm(context,630,6,30,s.dailyMorningEnabled(),period) else setAlarm(context,1630,16,30,s.dailyEveningEnabled(),period)}
 private fun setAlarm(context:Context,code:Int,hour:Int,minute:Int,enabled:Boolean,period:String){
  val am=context.getSystemService(Context.ALARM_SERVICE) as AlarmManager;val intent=Intent(context,DailyForecastReceiver::class.java).putExtra("period",period)
  val pi=PendingIntent.getBroadcast(context,code,intent,PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE);am.cancel(pi);if(!enabled)return
  val next=Calendar.getInstance().apply{set(Calendar.HOUR_OF_DAY,hour);set(Calendar.MINUTE,minute);set(Calendar.SECOND,0);set(Calendar.MILLISECOND,0);if(timeInMillis<=System.currentTimeMillis())add(Calendar.DAY_OF_YEAR,1)}
  if(Build.VERSION.SDK_INT>=31&&!am.canScheduleExactAlarms())am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,next.timeInMillis,pi) else am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,next.timeInMillis,pi)
 }
}
class DailyForecastReceiver:BroadcastReceiver(){override fun onReceive(context:Context,intent:Intent?){val period=intent?.getStringExtra("period")?:"morning";DailyForecastScheduler.scheduleNext(context,period);val work=OneTimeWorkRequestBuilder<DailyForecastWorker>().setInputData(workDataOf("period" to period)).build();WorkManager.getInstance(context).enqueue(work)}}
'''
(base/"widget/DailyForecastReceiver.kt").write_text(scheduler)
daily=r'''package at.unwetterradar.android.worker
import android.content.Context
import android.location.Geocoder
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import at.unwetterradar.android.data.ForecastApi
import at.unwetterradar.android.data.WarningStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.Locale
class DailyForecastWorker(c:Context,p:WorkerParameters):CoroutineWorker(c,p){
 override suspend fun doWork()=withContext(Dispatchers.IO){
  val store=WarningStore(applicationContext);val target=when(store.dailyTarget()){"home"->store.homeLocation();"custom"->store.dailyCustomLocation();else->store.location()}?:return@withContext Result.success()
  val days=runCatching{val state=Geocoder(applicationContext,Locale.GERMAN).getFromLocation(target.first,target.second,1)?.firstOrNull()?.adminArea;ForecastApi().load(target.first,target.second,state).first}.getOrNull()?:return@withContext Result.retry()
  if(days.isEmpty())return@withContext Result.success()
  val evening=inputData.getString("period")=="evening";val today=days[0];val tomorrow=days.getOrNull(1)
  val title=if(evening)"Wetter heute Nacht und morgen" else "Wetterprognose für heute"
  val body=if(evening)target.third+": heute Nacht Tiefstwert etwa "+today.min.toInt()+" °C. Morgen "+(tomorrow?.symbol?:today.symbol)+" "+(tomorrow?.min?.toInt()?:today.min.toInt())+"–"+(tomorrow?.max?.toInt()?:today.max.toInt())+" °C, Regen "+(tomorrow?.rain?:today.rain)+" mm." else target.third+": "+today.symbol+" "+today.min.toInt()+"–"+today.max.toInt()+" °C, Niederschlag etwa "+today.rain+" mm."
  val channel="daily_forecast"
  if(Build.VERSION.SDK_INT>=26){val nm=applicationContext.getSystemService(Context.NOTIFICATION_SERVICE) as android.app.NotificationManager;nm.createNotificationChannel(android.app.NotificationChannel(channel,"Tägliche Wetterprognose",android.app.NotificationManager.IMPORTANCE_DEFAULT))}
  val n=NotificationCompat.Builder(applicationContext,channel).setSmallIcon(android.R.drawable.ic_menu_compass).setContentTitle(title).setContentText(body).setStyle(NotificationCompat.BigTextStyle().bigText(body)).setAutoCancel(true).build()
  runCatching{NotificationManagerCompat.from(applicationContext).notify(if(evening)1630 else 630,n)};Result.success()
 }
}
'''
(base/"worker/DailyForecastWorker.kt").write_text(daily)
p=base/"widget/WidgetClockReceiver.kt"; s=p.read_text()
s=s.replace("            schedule(context)\n            return","            schedule(context)\n            DailyForecastScheduler.schedule(context)\n            return",1)
s=s.replace("androidx.work.OneTimeWorkRequestBuilder<at.unwetterradar.android.worker.WarningRefreshWorker>().build()","androidx.work.OneTimeWorkRequestBuilder<at.unwetterradar.android.worker.WarningRefreshWorker>().setInputData(androidx.work.workDataOf(\"refresh_location\" to true)).build()",1)
p.write_text(s)
m=Path("app/src/main/AndroidManifest.xml"); x=m.read_text()
if "ACCESS_BACKGROUND_LOCATION" not in x:x=x.replace('<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />','<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />\n    <uses-permission android:name="android.permission.ACCESS_BACKGROUND_LOCATION" />')
if "DailyForecastReceiver" not in x:x=x.replace('<receiver android:name=".widget.WidgetClockReceiver"','<receiver android:name=".widget.DailyForecastReceiver" android:enabled="true" android:exported="false" />\n        <receiver android:name=".widget.WidgetClockReceiver"')
m.write_text(x)
print("Added hourly GPS refresh, widget GPS refresh, home display, and daily forecast notifications.")


# Final widget appearance: compact 4x2 typography and weather/time-specific illustrated backgrounds.
from pathlib import Path
base = Path("app/src/main/java/at/unwetterradar/android")
widget = base / "widget/WarningWidget.kt"
ws = widget.read_text()
if "import androidx.glance.ImageProvider" not in ws:
    ws = ws.replace("import androidx.glance.GlanceModifier", "import androidx.glance.GlanceModifier\nimport androidx.glance.ImageProvider", 1)
if "import at.unwetterradar.android.R" not in ws:
    ws = ws.replace("import at.unwetterradar.android.MainActivity", "import at.unwetterradar.android.MainActivity\nimport at.unwetterradar.android.R", 1)
ws = ws.replace(
    "val widgetBackground = when { isNight -> Color(0xFF101A2B); (weather?.precipitation ?: 0.0) > 0.1 -> Color(0xFF263746); weather?.weatherCode == 0 -> Color(0xFF315C83); else -> Color(0xFF40515F) }",
    """val backgroundImage = when {
            isNight -> R.drawable.widget_bg_night
            weather?.weatherCode in listOf(71, 73, 75, 77, 85, 86) -> R.drawable.widget_bg_snow
            weather?.weatherCode in listOf(51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99) -> R.drawable.widget_bg_rain
            weather?.weatherCode == 0 || weather?.weatherCode == 1 -> R.drawable.widget_bg_sunny
            else -> R.drawable.widget_bg_cloudy
        }"""
)
# The provider minimum height is 170dp, so a 170dp threshold incorrectly
# classified the compact 4x2 widget as 4x3 on common launchers.
ws = ws.replace("val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.48f",
                "val scale = if (LocalSize.current.height >= 210.dp) 1.55f else 0.82f")
ws = ws.replace("val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 1.0f",
                "val scale = if (LocalSize.current.height >= 210.dp) 1.55f else 0.82f")
ws = ws.replace("val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.82f",
                "val scale = if (LocalSize.current.height >= 210.dp) 1.55f else 0.82f")
# IMPORTANT: finalize_widget.py's last regression block currently emits 0.88f.
# Handle that exact final output too; otherwise the previous 0.82f-only patch
# silently did nothing and the 4x2 layout kept being classified as 4x3.
ws = ws.replace("val scale = if (LocalSize.current.height >= 170.dp) 1.55f else 0.88f",
                "val scale = if (LocalSize.current.height >= 210.dp) 1.55f else 1.05f")
ws = ws.replace(".background(widgetBackground)", ".background(ImageProvider(backgroundImage))")
expected = "val scale = if (LocalSize.current.height >= 210.dp) 1.55f else 1.05f"
if expected not in ws:
    raise SystemExit("Widget scaling patch failed: expected 4x2=0.88 and 4x3=1.55 was not generated")
widget.write_text(ws, encoding="utf-8")

from pathlib import Path
res = Path("app/src/main/res/drawable")
res.mkdir(parents=True, exist_ok=True)
vectors = {
"widget_bg_sunny": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="360dp" android:height="220dp" android:viewportWidth="360" android:viewportHeight="220"><path android:fillColor="#FF386C91" android:pathData="M0,0h360v220h-360z"/><path android:fillColor="#FF7EB8D4" android:pathData="M0,130 Q90,75 180,130 T360,125 V220 H0z"/><path android:fillColor="#FFFFD36A" android:pathData="M260,28a36,36 0,1 0,0.1 0"/><path android:fillColor="#FF315C78" android:pathData="M0,180 Q90,130 180,175 T360,165 V220 H0z"/></vector>""",
"widget_bg_cloudy": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="360dp" android:height="220dp" android:viewportWidth="360" android:viewportHeight="220"><path android:fillColor="#FF40566A" android:pathData="M0,0h360v220h-360z"/><path android:fillColor="#FF8298A8" android:pathData="M0,125 Q70,65 140,115 Q190,55 250,112 Q305,75 360,120 V220 H0z"/><path android:fillColor="#FF314657" android:pathData="M0,178 Q100,135 190,175 T360,165 V220 H0z"/></vector>""",
"widget_bg_rain": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="360dp" android:height="220dp" android:viewportWidth="360" android:viewportHeight="220"><path android:fillColor="#FF263D55" android:pathData="M0,0h360v220h-360z"/><path android:fillColor="#FF718A9B" android:pathData="M0,118 Q55,72 115,112 Q165,52 230,110 Q295,70 360,118 V175 H0z"/><path android:fillColor="#FF8CC7E8" android:pathData="M65,165l-12,30h7l12,-30zM130,165l-12,30h7l12,-30zM205,165l-12,30h7l12,-30zM280,165l-12,30h7l12,-30z"/><path android:fillColor="#FF1C3043" android:pathData="M0,196 Q100,170 200,195 T360,190 V220 H0z"/></vector>""",
"widget_bg_snow": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="360dp" android:height="220dp" android:viewportWidth="360" android:viewportHeight="220"><path android:fillColor="#FF536F86" android:pathData="M0,0h360v220h-360z"/><path android:fillColor="#FFB7D2E0" android:pathData="M0,150 Q80,95 160,145 Q245,90 360,145 V220 H0z"/><path android:fillColor="#FFEAF5FA" android:pathData="M0,184 Q90,150 180,184 Q270,145 360,180 V220 H0z"/><path android:fillColor="#FFFFFFFF" android:pathData="M70,50h5v18h-5zM63,57h19v4h-19zM250,35h5v18h-5zM243,42h19v4h-19z"/></vector>""",
"widget_bg_night": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="360dp" android:height="220dp" android:viewportWidth="360" android:viewportHeight="220"><path android:fillColor="#FF101A35" android:pathData="M0,0h360v220h-360z"/><path android:fillColor="#FF273C61" android:pathData="M0,155 Q95,95 180,150 T360,145 V220 H0z"/><path android:fillColor="#FFFFE6A6" android:pathData="M268,28a30,30 0,1 0,0.1 0"/><path android:fillColor="#FF101A35" android:pathData="M286,8a28,28 0,1 1,-18 48a29,29 0,0 0,18 -48"/><path android:fillColor="#FF172947" android:pathData="M0,190 Q100,150 200,190 T360,180 V220 H0z"/></vector>"""
}
for name, xml in vectors.items():
    (res / (name + ".xml")).write_text(xml, encoding="utf-8")
print("4x2 Schrift verkleinert; 4x3 Skalierung unverändert; illustrierte Wetter-/Tageszeit-Hintergründe ergänzt.")


# Replace the original vector placeholders with genuine Unsplash photographs.
# The images are downloaded during CI, cropped to a wide widget ratio, and
# gently darkened so white weather text remains legible over every scene.
import io
import time
import urllib.error
import urllib.request
from PIL import Image, ImageOps

photo_dir = Path("app/src/main/res/drawable-nodpi")
photo_dir.mkdir(parents=True, exist_ok=True)
photos = {
    "widget_photo_sunny": (
        "https://images.unsplash.com/photo-1770752986377-1982c76424e8?auto=format&fit=crop&crop=entropy&fm=jpg&q=82&w=1600&h=900",
        "https://unsplash.com/photos/dramatic-mountain-range-with-sun-breaking-through-clouds-nTZZj8dPQhM",
    ),
    "widget_photo_cloudy": (
        "https://images.unsplash.com/photo-1771159270549-a544f4a76411?auto=format&fit=crop&crop=entropy&fm=jpg&q=82&w=1600&h=900",
        "https://unsplash.com/photos/mountains-and-lake-with-a-cloudy-sky-Tg_Vra-yhHc",
    ),
    "widget_photo_rain": (
        "https://images.unsplash.com/photo-1783012114219-6a42c5a4bfb3?auto=format&fit=crop&crop=entropy&fm=jpg&q=82&w=1600&h=900",
        "https://unsplash.com/photos/dark-storm-clouds-with-heavy-rain-over-a-flat-landscape-H9nT7mYrtlM",
    ),
    "widget_photo_snow": (
        "https://images.unsplash.com/photo-1486496146582-9ffcd0b2b2b7?auto=format&fit=crop&crop=entropy&fm=jpg&q=82&w=1600&h=900",
        "https://unsplash.com/photos/snowy-mountain-surrounded-with-trees-xAgvgQpYsf4",
    ),
    "widget_photo_night": (
        "https://images.unsplash.com/photo-1768590238594-625fe0d913aa?auto=format&fit=crop&crop=entropy&fm=jpg&q=82&w=1600&h=900",
        "https://unsplash.com/photos/starry-night-sky-over-a-snowy-mountain-landscape-I3VWe-dSHKY",
    ),
}
for photo_index, (resource_name, (url, _)) in enumerate(photos.items()):
    # Unsplash applies burst limits to anonymous CDN downloads; pace requests
    # and retry HTTP 429/503 responses rather than failing the Android build.
    raw = None
    for attempt in range(5):
        request = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; TomsWetterApp/1.0)",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        })
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                raw = response.read()
            break
        except urllib.error.HTTPError as error:
            if error.code not in (429, 503) or attempt == 4:
                raise
            delay = 30 * (attempt + 1)
            print(f"Unsplash rate limit for {resource_name}; retrying in {delay}s")
            time.sleep(delay)
    if raw is None:
        raise SystemExit(f"Could not download photo: {resource_name}")
    image = Image.open(io.BytesIO(raw)).convert("RGB")
    image = ImageOps.fit(image, (1600, 900), method=Image.Resampling.LANCZOS, centering=(0.5, 0.48))
    # A subtle dark veil improves contrast without hiding the photographic scene.
    veil = Image.new("RGB", image.size, (7, 16, 29))
    image = Image.blend(image, veil, 0.27)
    output = photo_dir / (resource_name + ".jpg")
    image.save(output, "JPEG", quality=84, optimize=True, progressive=True)
    if output.stat().st_size < 20000:
        raise SystemExit(f"Downloaded photo appears incomplete: {resource_name}")
    print(f"Installed photo background: {resource_name} ({output.stat().st_size} bytes)")
    if photo_index < len(photos) - 1:
        time.sleep(15)

widget = base / "widget/WarningWidget.kt"
source = widget.read_text(encoding="utf-8")
for weather in ("sunny", "cloudy", "rain", "snow", "night"):
    source = source.replace(f"R.drawable.widget_bg_{weather}", f"R.drawable.widget_photo_{weather}")
widget.write_text(source, encoding="utf-8")
for weather in ("sunny", "cloudy", "rain", "snow", "night"):
    old_vector = res / f"widget_bg_{weather}.xml"
    if old_vector.exists():
        old_vector.unlink()

assets = Path("app/src/main/assets")
assets.mkdir(parents=True, exist_ok=True)
credits = [
    "Tom's Wetter App – Hintergrundfoto-Nachweise",
    "Alle Fotos werden lokal in der App gespeichert und unter der Unsplash License verwendet.",
    "",
]
for resource_name, (_, credit_url) in photos.items():
    credits.append(f"{resource_name}: {credit_url}")
(assets / "photo_credits.txt").write_text("\n".join(credits) + "\n", encoding="utf-8")
print("Genuine Unsplash photo backgrounds installed with local offline copies and photo credits.")
