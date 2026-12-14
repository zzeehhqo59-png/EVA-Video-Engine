# EVA Video Engine

แอป Android เปล่า เริ่มต้นจากศูนย์

โปรเจกต์นี้เป็นโครงแอป Android ที่สร้างขึ้นใหม่ หน้าแรกมีเพียงข้อความ "EVA Video Engine" ยังไม่ได้กำหนดว่าแอปจะทำอะไร

## ข้อมูลโปรเจกต์

| รายการ | ค่า |
| --- | --- |
| ชื่อแอป | EVA Video Engine |
| applicationId | `io.github.zzeehhqo59.evavideo` |
| เวอร์ชันปัจจุบัน | 0.1.0 (versionCode 1) |

## เทคโนโลยีที่ใช้

- Kotlin 2.0.21
- Jetpack Compose (Compose BOM 2024.12.01) พร้อม Material3
- Android Gradle Plugin 8.7.3, Gradle 8.9 (Gradle Wrapper), JDK 17
- compileSdk 35, targetSdk 35, minSdk 26
- จัดการเวอร์ชันไลบรารีด้วย Version Catalog (`gradle/libs.versions.toml`)

## โครงสร้าง

```
app/src/main/kotlin/io/github/zzeehhqo59/evavideo/MainActivity.kt   หน้าหลัก
app/src/main/res/                                                  ทรัพยากรของแอป
.github/workflows/build.yml                                        CI สร้าง debug APK
```

## วิธี build

ต้องมี JDK 17 และ Android SDK (platform 35, build-tools 35.0.0)

```bash
# สร้าง debug APK
./gradlew assembleDebug
# ไฟล์ที่ได้: app/build/outputs/apk/debug/app-debug.apk

# รัน unit test
./gradlew test
```

บน GitHub ทุกครั้งที่ push หรือเปิด pull request เข้า `main` GitHub Actions จะ build debug APK ให้อัตโนมัติ และดาวน์โหลดได้จากหน้า Actions ของรันนั้น (ส่วน Artifacts)

## กติกาเรื่องเวอร์ชัน

- เพิ่ม `versionCode` ทุกครั้งที่ออกเวอร์ชันใหม่ (ค่าอยู่ใน `app/build.gradle.kts`)
- ห้ามเปลี่ยน `applicationId` เพราะถ้าเปลี่ยนจะอัปเดตทับแอปเดิมไม่ได้
- ห้ามถอนการติดตั้งแอปเพื่อแก้ปัญหาการอัปเดต
