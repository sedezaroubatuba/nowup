package com.nowupbrasil.lojista;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.Toast;
import org.json.JSONTokener;

public class MainActivity extends Activity {
    private static final String HOST = "nowupbrasil.com";
    private static final String BASE = "https://" + HOST;
    private static final String ENTRY = BASE + "/lojista/entrar";
    private static final int PICK_FILE = 100;
    private WebView web;
    private Button share;
    private ValueCallback<Uri[]> pendingFiles;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.WHITE);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                         insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        LinearLayout toolbar = new LinearLayout(this);
        toolbar.setBackgroundColor(Color.rgb(113,56,212));
        Button home = new Button(this);
        home.setText("Painel");
        home.setOnClickListener(v -> web.loadUrl(ENTRY));
        toolbar.addView(home, new LinearLayout.LayoutParams(0,-2,1));
        share = new Button(this);
        share.setText("Compartilhar cardápio");
        share.setEnabled(false);
        share.setOnClickListener(v -> shareMenu());
        toolbar.addView(share, new LinearLayout.LayoutParams(0,-2,2));
        root.addView(toolbar);
        web = new WebView(this);
        root.addView(web, new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(true);
        web.getSettings().setMixedContentMode(android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.getSettings().setSupportMultipleWindows(false);
        web.getSettings().setJavaScriptCanOpenWindowsAutomatically(false);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return request.isForMainFrame() && route(request.getUrl());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) { return route(Uri.parse(url)); }
            @Override public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
                share.setEnabled(false);
                Uri uri = Uri.parse(url);
                if (!allowed(uri)) { view.stopLoading(); view.loadUrl(ENTRY); }
            }
            @Override public void onPageFinished(WebView view, String url) {
                CookieManager.getInstance().flush();
                Uri uri = Uri.parse(url);
                share.setEnabled(trusted(uri) && "/painel".equals(uri.getPath()));
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (pendingFiles != null) pendingFiles.onReceiveValue(null);
                pendingFiles = callback;
                try { startActivityForResult(params.createIntent(), PICK_FILE); return true; }
                catch (Exception e) { pendingFiles.onReceiveValue(null); pendingFiles = null; return false; }
            }
        });
        web.loadUrl(ENTRY);
    }
    private boolean trusted(Uri uri) {
        return "https".equals(uri.getScheme()) &&
            (HOST.equalsIgnoreCase(uri.getHost()) || ("www."+HOST).equalsIgnoreCase(uri.getHost())) &&
            (uri.getPort() == -1 || uri.getPort() == 443);
    }
    private boolean allowed(Uri uri) {
        if (!trusted(uri)) return false;
        String p = uri.getPath();
        if (p == null) return false;
        if (p.equals("/entrar")) {
            String type = uri.getQueryParameter("tipo");
            return type == null || type.equals("profissional");
        }
        return p.equals("/lojista") || p.startsWith("/lojista/") ||
            p.equals("/painel") || p.startsWith("/painel/") ||
            p.equals("/sair") || p.equals("/cadastro/profissional") || p.equals("/cadastro/sucesso") ||
            p.equals("/recuperar-senha") || p.equals("/redefinir-senha") ||
            p.equals("/confirmar-email") || p.equals("/verificar-email") ||
            p.equals("/termos") || p.equals("/privacidade");
    }
    private boolean route(Uri uri) {
        if (allowed(uri)) return false;
        if (trusted(uri)) {
            String p = uri.getPath();
            if ("/".equals(p) || "/app".equals(p)) { web.loadUrl(ENTRY); return true; }
            if (p != null && p.startsWith("/p/")) { openOutside(uri); return true; }
            Toast.makeText(this,"Use o painel lojista para continuar.",Toast.LENGTH_SHORT).show();
            return true;
        }
        String scheme = uri.getScheme();
        if ("https".equals(scheme) || "tel".equals(scheme) || "mailto".equals(scheme) || "whatsapp".equals(scheme)) openOutside(uri);
        return true;
    }
    private void openOutside(Uri uri) {
        try { startActivity(new Intent(Intent.ACTION_VIEW,uri)); }
        catch (Exception e) { Toast.makeText(this,"Não foi possível abrir o link.",Toast.LENGTH_SHORT).show(); }
    }
    private void shareMenu() {
        if (!trusted(Uri.parse(web.getUrl())) || !"/painel".equals(Uri.parse(web.getUrl()).getPath())) return;
        String js = "(function(){var e=document.querySelector('[data-nowup-share-menu]');if(e&&e.dataset.menuPath)return new URL(e.dataset.menuPath,location.origin).href;var a=document.querySelector('a[href*=\\\"/menu?origem=externo\\\"],a[href*=\\\"/cardapio?origem=externo\\\"]');return a?a.href:null;})()";
        web.evaluateJavascript(js, value -> {
            try {
                Object parsed = new JSONTokener(value).nextValue();
                if (!(parsed instanceof String)) throw new Exception();
                Uri link = Uri.parse((String) parsed);
                if (!trusted(link) || link.getPath() == null || !link.getPath().matches("/p/[a-zA-Z0-9-]+/(menu|cardapio)")) throw new Exception();
                String publicLink = BASE + link.getPath().replaceFirst("/cardapio$", "/menu") + "?origem=externo";
                Intent intent = new Intent(Intent.ACTION_SEND);
                intent.setType("text/plain");
                intent.putExtra(Intent.EXTRA_TEXT,publicLink);
                startActivity(Intent.createChooser(intent,"Compartilhar meu cardápio"));
            } catch (Exception e) { Toast.makeText(this,"Ative seu cardápio para compartilhar o link.",Toast.LENGTH_LONG).show(); }
        });
    }
    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request,result,data);
        if (request == PICK_FILE && pendingFiles != null) {
            pendingFiles.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result,data));
            pendingFiles = null;
        }
    }
    @Override public void onBackPressed() {
        if (web.canGoBack()) web.goBack(); else super.onBackPressed();
    }
    @Override protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();
    }
    @Override protected void onDestroy() {
        if (pendingFiles != null) pendingFiles.onReceiveValue(null);
        web.destroy(); super.onDestroy();
    }
}
