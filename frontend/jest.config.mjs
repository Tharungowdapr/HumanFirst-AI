import nextJest from "next/jest.js";

const createJestConfig = nextJest({ dir: "./" });

/** @type {import('jest').Config} */
const config = {
  testEnvironment: "node",
  testMatch: ["<rootDir>/tests/unit/**/*.test.ts"],
  modulePathIgnorePatterns: ["<rootDir>/.next/"],
  clearMocks: true,
  restoreMocks: true,
};

export default createJestConfig(config);
