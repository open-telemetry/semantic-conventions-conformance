plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":dubbo:scenarios"))
    implementation(project(":scenario-sdk"))
    implementation(platform(libs.opentelemetry.instrumentation.bom.alpha))
    runtimeOnly(libs.opentelemetry.instrumentation.dubbo)
}
