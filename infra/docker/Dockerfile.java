FROM maven:3.9.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY packages/auth-contract packages/auth-contract
COPY apps/user-service apps/user-service
COPY apps/api-gateway apps/api-gateway
ARG SERVICE
RUN --mount=type=cache,target=/root/.m2,sharing=locked mvn -B -q -pl apps/${SERVICE} -am -DskipTests package && cp apps/${SERVICE}/target/${SERVICE}-0.1.0-SNAPSHOT.jar /app.jar

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /app.jar .
COPY infra/migrations infra/migrations
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65 -XX:ActiveProcessorCount=2"
USER 10001:10001
ENTRYPOINT ["java","-jar","/app/app.jar"]
