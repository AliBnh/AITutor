package org.aitutor.users;

import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

@Configuration
@ConditionalOnProperty(name="aitutor.bootstrap", havingValue="true")
class Bootstrap {
    @Bean ApplicationRunner bootstrapAdmin(Accounts accounts, JdbcTemplate db, TransactionTemplate transaction,
                    @Value("${AITUTOR_BOOTSTRAP_EMAIL}") String email,
                    @Value("${AITUTOR_BOOTSTRAP_PASSWORD}") String password,
                    @Value("${spring.main.web-application-type:servlet}") String webMode) {
        return args -> {
            if (!"none".equals(webMode)) throw new IllegalStateException("Bootstrap requires a non-web deployment command");
            if (!email.matches("[^@\\s]+@[^@\\s]+\\.[^@\\s]+") || email.length() > 255)
                throw new IllegalArgumentException("Invalid bootstrap account email");
            transaction.executeWithoutResult(status -> {
                db.execute("SELECT pg_advisory_xact_lock(450112653)");
                if (Boolean.TRUE.equals(db.queryForObject(
                        "SELECT EXISTS (SELECT 1 FROM users.account_roles WHERE role='ADMIN')", Boolean.class)))
                    throw new IllegalStateException("Administrator bootstrap already completed");
                accounts.create(email,password,"Admin","AITutor",Set.of("ADMIN"));
            });
        };
    }
}
