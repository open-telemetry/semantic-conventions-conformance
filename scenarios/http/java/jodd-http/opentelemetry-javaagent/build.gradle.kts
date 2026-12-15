plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(libs.jodd.http)
    implementation(project(":http-test-client"))
    implementation(project(":scenario-support"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
