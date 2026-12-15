plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    implementation(libs.dubbo)
    implementation(project(":scenario-support"))
}
