package com.example.assistant.common;

public class AiResponseException extends RuntimeException {
    public AiResponseException(String message) {
        super(message);
    }
}
