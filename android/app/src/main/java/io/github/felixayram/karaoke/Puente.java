package io.github.felixayram.karaoke;

import android.app.PendingIntent;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.content.pm.PackageManager;
import android.media.AudioAttributes;
import android.media.AudioDeviceInfo;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.net.ConnectivityManager;
import android.net.Uri;
import android.os.Build;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import androidx.core.content.FileProvider;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.Arrays;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** Lo que app/movil.py le pide a Android. */
public final class Puente {
    static Principal act;
    static Context ctx;
    private static AudioFocusRequest pedido;

    static AudioManager audio() { return (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE); }

    /** Por dónde sale el sonido: cable, bt o parlante. */
    public static String ruta() {
        boolean bt = false;
        for (AudioDeviceInfo d : audio().getDevices(AudioManager.GET_DEVICES_OUTPUTS)) {
            int t = d.getType();
            if (t == AudioDeviceInfo.TYPE_WIRED_HEADSET || t == AudioDeviceInfo.TYPE_WIRED_HEADPHONES || t == AudioDeviceInfo.TYPE_USB_HEADSET || t == AudioDeviceInfo.TYPE_USB_DEVICE) return "cable";
            if (t == AudioDeviceInfo.TYPE_BLUETOOTH_A2DP || t == 26 || t == 27) bt = true;      // 26 y 27: Bluetooth LE
        }
        return bt ? "bt" : "parlante";
    }

    /** Nombre para mostrar, o null si no sirve para cantar (llamadas, radio, auricular de la oreja). */
    private static String nombre(AudioDeviceInfo d) {
        String p = String.valueOf(d.getProductName()).trim(), dir = Build.VERSION.SDK_INT >= 28 ? d.getAddress() : "";
        switch (d.getType()) {
            case AudioDeviceInfo.TYPE_BUILTIN_MIC: return dir.contains("back") ? "Micrófono de atrás" : dir.contains("front") || dir.contains("top") ? "Micrófono de arriba" : "Micrófono principal";
            case AudioDeviceInfo.TYPE_BUILTIN_SPEAKER: return "Parlante";
            case AudioDeviceInfo.TYPE_WIRED_HEADSET: return d.isSource() ? "Micrófono de los auriculares" : "Auriculares con cable";
            case AudioDeviceInfo.TYPE_WIRED_HEADPHONES: return "Auriculares con cable";
            case AudioDeviceInfo.TYPE_LINE_ANALOG: return "Entrada de línea";
            case AudioDeviceInfo.TYPE_USB_DEVICE: case AudioDeviceInfo.TYPE_USB_HEADSET: case AudioDeviceInfo.TYPE_USB_ACCESSORY: return "USB: " + p;
            case AudioDeviceInfo.TYPE_HDMI: return d.isSink() ? "Tele (HDMI)" : null;
            case AudioDeviceInfo.TYPE_BLUETOOTH_A2DP: case 26: case 27: return d.isSink() ? "Bluetooth: " + p : null;      // el micrófono Bluetooth pasa todo a calidad de llamada
            default: return null;
        }
    }

    private static org.json.JSONArray lista(int cual) throws org.json.JSONException {
        org.json.JSONArray r = new org.json.JSONArray();
        java.util.Set<String> ya = new java.util.HashSet<>();
        for (AudioDeviceInfo d : audio().getDevices(cual)) {
            String n = nombre(d);
            if (n == null || !ya.add(n)) continue;
            int t = d.getType();
            r.put(new org.json.JSONObject().put("id", d.getId()).put("name", n)
                .put("ruta", t == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER || t == AudioDeviceInfo.TYPE_HDMI ? "parlante" : n.startsWith("Bluetooth") ? "bt" : "cable"));
        }
        return r;
    }

    /** Lo que se puede elegir para cantar y para escuchar. */
    public static String aparatos() throws org.json.JSONException {
        return new org.json.JSONObject().put("in", lista(AudioManager.GET_DEVICES_INPUTS)).put("out", lista(AudioManager.GET_DEVICES_OUTPUTS)).toString();
    }

    public static double volumen() {
        return (double) audio().getStreamVolume(AudioManager.STREAM_MUSIC) / Math.max(1, audio().getStreamMaxVolume(AudioManager.STREAM_MUSIC));
    }

    /** Otra app pudo dejar el micrófono silenciado para todo el celular. */
    public static void abrirMic() {
        if (audio().getMode() == AudioManager.MODE_NORMAL && audio().isMicrophoneMute()) audio().setMicrophoneMute(false);
    }

    public static String porque() {
        AudioManager a = audio();
        if (a.getMode() != AudioManager.MODE_NORMAL) return "Hay una llamada en curso y el celular no comparte el micrófono. Cortala y volvé a entrar.";
        if (a.isMicrophoneMute()) return "El micrófono del celular está silenciado. Activalo desde los botones rápidos.";
        if (Build.VERSION.SDK_INT >= 29) for (android.media.AudioRecordingConfiguration c : a.getActiveRecordingConfigurations())
            if (c.isClientSilenced()) return "Android está callando el micrófono. Bajá los botones rápidos del celular y fijate que «Acceso al micrófono» esté prendido. Si está, otra app lo está usando (una grabadora, una llamada o el asistente de voz): cerrala y volvé a entrar.";
        return "";
    }

    /** Que la música de otras apps se calle mientras cantás. */
    public static synchronized void foco(boolean si) {
        if (Build.VERSION.SDK_INT < 26) {
            if (si) audio().requestAudioFocus(null, AudioManager.STREAM_MUSIC, AudioManager.AUDIOFOCUS_GAIN);
            else audio().abandonAudioFocus(null);
            return;
        }
        if (si && pedido == null) {
            pedido = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
                .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
                .setOnAudioFocusChangeListener(c -> { if (c == AudioManager.AUDIOFOCUS_LOSS || c == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) { if (act != null) act.pausar(); } })
                .build();
            audio().requestAudioFocus(pedido);
        } else if (!si && pedido != null) {
            audio().abandonAudioFocusRequest(pedido);
            pedido = null;
        }
    }

    public static void abrir(String url) {
        try { ctx.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); }
        catch (ActivityNotFoundException e) { /* sin navegador */ }
    }

    /** Página de Google para entrar a YouTube. Espera a que la persona termine o la cierre; devuelve las cookies o "". */
    public static String entrar(String url) throws InterruptedException {
        Principal a = act;
        if (a == null) return "";
        BlockingQueue<String> r = new ArrayBlockingQueue<>(1);
        a.entrar(url, r);
        return r.take();
    }

    public static boolean datosMoviles() {
        return ((ConnectivityManager) ctx.getSystemService(Context.CONNECTIVITY_SERVICE)).isActiveNetworkMetered();
    }

    /** Android 12+ deja que una app se actualice sin preguntar si ella misma instaló la versión anterior. */
    public static boolean callada() throws PackageManager.NameNotFoundException {
        PackageManager p = ctx.getPackageManager();
        return Build.VERSION.SDK_INT >= 31 && p.canRequestPackageInstalls() && ctx.getPackageName().equals(p.getInstallSourceInfo(ctx.getPackageName()).getInstallingPackageName());
    }

    /** Android comprueba que la firma sea la misma que la de la versión instalada. */
    public static void instalar(String ruta, boolean callado) throws IOException {
        PackageInstaller pi = ctx.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams p = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        p.setAppPackageName(ctx.getPackageName());
        if (Build.VERSION.SDK_INT >= 31) p.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
        int id = pi.createSession(p);
        File f = new File(ruta);
        try (PackageInstaller.Session s = pi.openSession(id)) {
            try (InputStream i = new FileInputStream(f); OutputStream o = s.openWrite("karaoke", 0, f.length())) {
                byte[] b = new byte[1 << 16];
                for (int n; (n = i.read(b)) > 0; ) o.write(b, 0, n);
                s.fsync(o);
            }
            Intent i = new Intent(ctx, Instalacion.class).putExtra("callado", callado);
            s.commit(PendingIntent.getBroadcast(ctx, id, i, PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0)).getIntentSender());
        } catch (IOException | RuntimeException e) {
            pi.abandonSession(id);
            throw e;
        }
    }

    public static void compartir(String ruta) {
        Uri u = FileProvider.getUriForFile(ctx, "io.github.felixayram.karaoke.archivos", new File(ruta));
        Intent i = new Intent(Intent.ACTION_SEND).setType("audio/mp4").putExtra(Intent.EXTRA_STREAM, u).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setClipData(android.content.ClipData.newRawUri("", u));
        ctx.startActivity(Intent.createChooser(i, "Compartir grabación").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_GRANT_READ_URI_PERMISSION));
    }

    private static SecretKey clave() throws Exception {
        KeyStore k = KeyStore.getInstance("AndroidKeyStore");
        k.load(null);
        if (k.containsAlias("usdb")) return (SecretKey) k.getKey("usdb", null);
        KeyGenerator g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        g.init(new KeyGenParameterSpec.Builder("usdb", KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return g.generateKey();
    }

    public static String guardar(String t) throws Exception {
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.ENCRYPT_MODE, clave());
        byte[] iv = c.getIV(), d = c.doFinal(t.getBytes(StandardCharsets.UTF_8)), r = Arrays.copyOf(iv, iv.length + d.length);
        System.arraycopy(d, 0, r, iv.length, d.length);
        return Base64.encodeToString(r, Base64.NO_WRAP);
    }

    public static String leer(String t) throws Exception {
        byte[] r = Base64.decode(t, Base64.NO_WRAP);
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.DECRYPT_MODE, clave(), new GCMParameterSpec(128, r, 0, 12));
        return new String(c.doFinal(r, 12, r.length - 12), StandardCharsets.UTF_8);
    }
}
