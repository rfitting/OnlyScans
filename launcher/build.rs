//! Links the program icon (app.res, compiled from app.rc + app.ico) into the Windows exe.
//! Regenerate app.res after changing the icon: windres -O res -i app.rc -o app.res

fn main() {
    println!("cargo:rerun-if-changed=app.res");
    println!("cargo:rerun-if-env-changed=ONLYSCANS_PAYLOAD");
    println!("cargo:rerun-if-env-changed=ONLYSCANS_PAYLOAD_ID");
    let target = std::env::var("TARGET").unwrap_or_default();
    if target.contains("windows-msvc") {
        let dir = std::env::var("CARGO_MANIFEST_DIR").unwrap();
        let res = std::path::Path::new(&dir).join("app.res");
        // The MSVC linker accepts compiled resource files directly.
        println!("cargo:rustc-link-arg-bins={}", res.display());
    }
}
