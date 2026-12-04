package org.aitutor.users;

import org.aitutor.auth.Tokens;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

@SpringBootApplication
public class UserApplication {
    public static void main(String[] args) { SpringApplication.run(UserApplication.class, args); }
    @Bean Tokens tokens(@Value("${AITUTOR_JWT_KEY}") String key) { return new Tokens(key); }
    @Bean PasswordEncoder passwords() { return new BCryptPasswordEncoder(12); }
}
