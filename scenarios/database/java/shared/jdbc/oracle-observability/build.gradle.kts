plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:jdbc:scenarios"))
    implementation(project(":scenario-sdk"))
    runtimeOnly(libs.oracle)
    runtimeOnly(libs.oracle.observability) {
        exclude(group = "com.oracle.database.jdbc", module = "ojdbc17")
    }
}
