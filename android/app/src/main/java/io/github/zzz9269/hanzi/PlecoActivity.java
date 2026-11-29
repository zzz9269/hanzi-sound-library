package io.github.zzz9269.hanzi;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;

/**
 * Opens a word in Pleco. Tries Pleco's own link scheme first
 * (plecoapi://x-callback-url/s?q=…), then hands the word to Pleco as shared
 * text, and if Pleco isn't installed says so and opens its Play Store page.
 */
public class PlecoActivity extends Activity {
    static final String EXTRA_WORD = "word";
    private static final String PKG = "com.pleco.chinesesystem";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        String w = getIntent().getStringExtra(EXTRA_WORD);
        if (w != null && !w.isEmpty() && !open(w)) {
            Toast.makeText(this, R.string.no_pleco, Toast.LENGTH_SHORT).show();
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=" + PKG)));
            } catch (ActivityNotFoundException ignored) {
                // no store app either: nothing more to do
            }
        }
        finish();
    }

    private boolean open(String w) {
        Intent link = new Intent(Intent.ACTION_VIEW,
                Uri.parse("plecoapi://x-callback-url/s?q=" + Uri.encode(w)));
        Intent share = new Intent(Intent.ACTION_SEND).setType("text/plain")
                .putExtra(Intent.EXTRA_TEXT, w).setPackage(PKG);
        for (Intent i : new Intent[]{link, share}) {
            try {
                startActivity(i);
                return true;
            } catch (ActivityNotFoundException ignored) {
                // try the next way in
            }
        }
        return false;
    }
}
