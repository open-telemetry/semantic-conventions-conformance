plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(libs.async.http.client)
    implementation(project(":http-test-client"))
    implementation(project(":scenario-support"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
