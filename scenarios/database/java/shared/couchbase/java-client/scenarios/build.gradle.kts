plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    implementation(libs.couchbase)
    implementation(project(":scenario-support"))
}
