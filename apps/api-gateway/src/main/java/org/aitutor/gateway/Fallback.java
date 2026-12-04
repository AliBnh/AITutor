package org.aitutor.gateway;

import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class Fallback {
    @RequestMapping("/gateway-fallback")
    ResponseEntity<Map<String,String>> unavailable() {
        return ResponseEntity.status(503).body(Map.of("error", "service_unavailable"));
    }
}
