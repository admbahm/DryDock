import Foundation
import CryptoKit
import Darwin
// CryptoKit combined layout is nonce, ciphertext, tag. No secrets in arguments.
umask(0o077)
let a = CommandLine.arguments
guard a.count == 4 else { fatalError("Usage: swift restore.swift ARCHIVE KEY NEW.zip") }
let sealed = try Data(contentsOf: URL(fileURLWithPath: a[1]))
let key = try Data(contentsOf: URL(fileURLWithPath: a[2]))
guard key.count == 32 else { fatalError("Expected a 32-byte recovery key") }
let plain = try AES.GCM.open(AES.GCM.SealedBox(combined: sealed), using: SymmetricKey(data: key))
try plain.write(to: URL(fileURLWithPath: a[3]), options: .withoutOverwriting)
