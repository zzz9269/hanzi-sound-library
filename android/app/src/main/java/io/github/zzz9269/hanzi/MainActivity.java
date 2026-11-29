package io.github.zzz9269.hanzi;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;

/** Opening the app opens the web app; the widget is the point of this APK. */
public class MainActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        DailyWidget.refreshAll(this);
        startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(DailyWidget.SITE))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        finish();
    }
}
