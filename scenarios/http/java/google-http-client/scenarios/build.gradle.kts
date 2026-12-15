plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    implementation(libs.google.http.client)
    implementation(project(":http-test-client"))
    implementation(project(":scenario-support"))
}
