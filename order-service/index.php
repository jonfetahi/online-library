
<?php

header("Content-Type: application/json");

$host = getenv("DB_HOST") ?: "order-db";
$dbname = getenv("DB_NAME") ?: "order_db";
$username = getenv("DB_USER") ?: "order_user";
$password = getenv("DB_PASS") ?: "order_password";

try {
    $pdo = new PDO(
        "mysql:host=$host;dbname=$dbname;charset=utf8mb4",
        $username,
        $password,
        [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC
        ]
    );
} catch (PDOException $e) {
    http_response_code(500);
    echo json_encode(["error" => "Database connection failed"]);
    exit;
}

$pdo->exec("
    CREATE TABLE IF NOT EXISTS orders (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        book_id INT NOT NULL,
        quantity INT NOT NULL,
        status VARCHAR(50) NOT NULL DEFAULT 'pending'
    )
");

$method = $_SERVER["REQUEST_METHOD"];
$path = parse_url($_SERVER["REQUEST_URI"], PHP_URL_PATH);
$parts = explode("/", trim($path, "/"));

$orderId = isset($parts[1]) ? (int)$parts[1] : null;

function getRequestData() {
    return json_decode(file_get_contents("php://input"), true) ?? [];
}

// Health check
if ($path === "/health" && $method === "GET") {
    echo json_encode([
        "status" => "healthy",
        "service" => "orders"
    ]);
    exit;
}

// CREATE: Place an order
if ($path === "/orders" && $method === "POST") {
    $data = getRequestData();

    if (
        empty($data["user_id"]) ||
        empty($data["book_id"]) ||
        empty($data["quantity"])
    ) {
        http_response_code(400);
        echo json_encode(["error" => "user_id, book_id and quantity are required"]);
        exit;
    }

    if (!is_numeric($data["quantity"]) || (int)$data["quantity"] <= 0) {
        http_response_code(400);
        echo json_encode(["error" => "Quantity must be a positive number"]);
        exit;
    }

    $stmt = $pdo->prepare(
        "INSERT INTO orders (user_id, book_id, quantity, status)
         VALUES (?, ?, ?, ?)"
    );

    $stmt->execute([
        $data["user_id"],
        $data["book_id"],
        (int)$data["quantity"],
        "pending"
    ]);

    http_response_code(201);

    echo json_encode([
        "id" => $pdo->lastInsertId(),
        "user_id" => $data["user_id"],
        "book_id" => $data["book_id"],
        "quantity" => (int)$data["quantity"],
        "status" => "pending"
    ]);
    exit;
}

// READ: Retrieve all orders
if ($path === "/orders" && $method === "GET") {
    $stmt = $pdo->query("SELECT * FROM orders ORDER BY id");

    echo json_encode($stmt->fetchAll());
    exit;
}

// READ: Retrieve one order
if ($orderId && $method === "GET") {
    $stmt = $pdo->prepare("SELECT * FROM orders WHERE id = ?");
    $stmt->execute([$orderId]);

    $order = $stmt->fetch();

    if (!$order) {
        http_response_code(404);
        echo json_encode(["error" => "Order not found"]);
        exit;
    }

    echo json_encode($order);
    exit;
}

// UPDATE: Update an order
if ($orderId && $method === "PUT") {
    $data = getRequestData();

    if (
        !isset($data["quantity"]) ||
        !isset($data["status"])
    ) {
        http_response_code(400);
        echo json_encode(["error" => "quantity and status are required"]);
        exit;
    }

    if (!is_numeric($data["quantity"]) || (int)$data["quantity"] <= 0) {
        http_response_code(400);
        echo json_encode(["error" => "Quantity must be a positive number"]);
        exit;
    }

    $stmt = $pdo->prepare(
        "UPDATE orders SET quantity = ?, status = ? WHERE id = ?"
    );

    $stmt->execute([
        (int)$data["quantity"],
        $data["status"],
        $orderId
    ]);

    if ($stmt->rowCount() === 0) {
        $check = $pdo->prepare("SELECT id FROM orders WHERE id = ?");
        $check->execute([$orderId]);

        if (!$check->fetch()) {
            http_response_code(404);
            echo json_encode(["error" => "Order not found"]);
            exit;
        }
    }

    echo json_encode(["message" => "Order updated successfully"]);
    exit;
}

// DELETE: Delete an order
if ($orderId && $method === "DELETE") {
    $stmt = $pdo->prepare("DELETE FROM orders WHERE id = ?");
    $stmt->execute([$orderId]);

    if ($stmt->rowCount() === 0) {
        http_response_code(404);
        echo json_encode(["error" => "Order not found"]);
        exit;
    }

    echo json_encode(["message" => "Order deleted successfully"]);
    exit;
}

// Unknown endpoint
http_response_code(404);
echo json_encode(["error" => "Endpoint not found"]);

?>
