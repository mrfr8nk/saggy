package com.sagentic.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.JsResult;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class SagenticActivity extends Activity {

    private static final String PREFS = "sagentic";
    private static final String KEY_URL = "server_url";
    // Default baked-in URL (the public tunnel for now). User can override.
    private static final String DEFAULT_URL = "https://recordings-providing-integrated-concept.trycloudflare.com";

    private WebView web;
    private LinearLayout fallback;
    private EditText urlField;
    private TextView status;
    private Button connect;
    private ValueCallback<Uri[]> filePathCallback;
    private String currentUrl;

    @SuppressLint({"SetJavaScriptEnabled", "NewApi"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.main);

        web = findViewById(R.id.web);
        fallback = findViewById(R.id.fallback);
        urlField = findViewById(R.id.urlfield);
        status = findViewById(R.id.status);
        connect = findViewById(R.id.connect);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, true);

        s.setUserAgentString(s.getUserAgentString() + " Sagentic/1.0");

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> filePaths, FileChooserParams params) {
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = filePaths;
                try {
                    Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    intent.setType("application/*");
                    if (params.getAcceptTypes() != null && params.getAcceptTypes().length > 0) {
                        intent.setType(params.getAcceptTypes()[0]);
                    }
                    if (params.getMode() == android.webkit.WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) {
                        intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                    }
                    Intent chooser = Intent.createChooser(intent, "Choose a file");
                    startActivityForResult(chooser, 1001);
                } catch (android.content.ActivityNotFoundException e) {
                    filePathCallback = null;
                    Toast.makeText(SagenticActivity.this, "No file app available", Toast.LENGTH_SHORT).show();
                    return false;
                }
                return true;
            }
        });

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri u = req.getUrl();
                if ("https".equals(u.getScheme()) || u.toString().equals(currentUrl)) {
                    view.loadUrl(u.toString());
                    return false;
                }
                startActivity(new Intent(Intent.ACTION_VIEW, u));
                return true;
            }

            @Override
            public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
                showFallback();
                status.setText("Couldn't reach server (" + description + ").");
            }

            @Override
            public void onReceivedSslError(WebView view, android.webkit.SslErrorHandler handler, android.net.http.SslError error) {
                handler.cancel();
            }
        });

        connect.setOnClickListener(v -> {
            String url = normalize(urlField.getText().toString());
            if (url == null) {
                status.setText("Enter a valid URL.");
                return;
            }
            openUrl(url, true);
        });

        String saved = getSharedPreferences(PREFS, MODE_PRIVATE).getString(KEY_URL, null);
        openUrl(saved != null ? saved : DEFAULT_URL, false);
    }

    private void openUrl(String url, boolean userSet) {
        currentUrl = url;
        if (userSet) {
            getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY_URL, url).apply();
        }
        fallback.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        web.loadUrl(url);
    }

    private void showFallback() {
        status.setText(R.string.load_failed);
        urlField.setText(currentUrl != null ? currentUrl : DEFAULT_URL);
        web.setVisibility(View.GONE);
        fallback.setVisibility(View.VISIBLE);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == 1001) {
            if (filePathCallback == null) return;
            Uri[] results = null;
            if (resultCode == RESULT_OK && data != null) {
                if (data.getClipData() != null) {
                    int n = data.getClipData().getItemCount();
                    results = new Uri[n];
                    for (int i = 0; i < n; i++) results[i] = data.getClipData().getItemAt(i).getUri();
                } else if (data.getData() != null) {
                    results = new Uri[]{data.getData()};
                }
            }
            filePathCallback.onReceiveValue(results);
            filePathCallback = null;
        }
    }

    @Override
    public void onBackPressed() {
        if (fallback.getVisibility() == View.VISIBLE) {
            super.onBackPressed();
            return;
        }
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    private String normalize(String raw) {
        if (raw == null) return null;
        String u = raw.trim();
        if (u.isEmpty()) return null;
        if (!u.startsWith("http://") && !u.startsWith("https://")) u = "https://" + u;
        while (u.endsWith("/")) u = u.substring(0, u.length() - 1);
        try {
            java.net.URL p = new java.net.URL(u);
            if (p.getHost().isEmpty()) return null;
        } catch (Exception e) {
            return null;
        }
        return u;
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
    }
}
