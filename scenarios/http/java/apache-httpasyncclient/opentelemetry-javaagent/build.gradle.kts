plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(libs.httpasyncclient)
    implementation(project(":http-test-client"))
    implementation(project(":scenario-support"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
