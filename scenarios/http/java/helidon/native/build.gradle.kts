plugins {
    id("otel-conformance.scenario-launcher")
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

dependencies {
    implementation(project(":helidon:scenarios"))
    implementation(project(":scenario-sdk"))
    implementation(libs.helidon.webserver.observe.tracing)
    implementation(libs.helidon.tracing.opentelemetry)
}
